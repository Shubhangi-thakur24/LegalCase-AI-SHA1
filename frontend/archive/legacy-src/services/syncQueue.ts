import { libraryApi } from "@/api/library";

export type SyncOperationType =
  | "bookmark"
  | "highlight"
  | "note"
  | "collection"
  | "progress"
  | "history";

export interface QueuedMutation {
  id: string;
  type: SyncOperationType;
  method: "POST" | "PUT" | "DELETE";
  endpoint: string;
  payload: any;
  retries: number;
  maxRetries: number;
  nextAttempt: number;
  createdAt: number;
}

const MAX_RETRIES = 5;
const BASE_DELAY_MS = 1000;
const MAX_DELAY_MS = 30000;
const STORAGE_KEY = "legalcase_sync_queue";

type QueueChangeListener = (queue: QueuedMutation[]) => void;

class SyncQueue {
  private queue: QueuedMutation[] = [];
  private listeners: Set<QueueChangeListener> = new Set();
  private processing = false;
  private intervalId: ReturnType<typeof setInterval> | null = null;

  constructor() {
    this.loadFromStorage();
    this.startProcessor();
  }

  private loadFromStorage() {
    try {
      const stored = localStorage.getItem(STORAGE_KEY);
      if (stored) this.queue = JSON.parse(stored);
    } catch {
      /* ignore */
    }
  }

  private persist() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(this.queue));
    } catch {
      /* ignore */
    }
    this.notifyListeners();
  }

  private notifyListeners() {
    this.listeners.forEach((l) => l([...this.queue]));
  }

  subscribe(listener: QueueChangeListener): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  getQueue(): QueuedMutation[] {
    return [...this.queue];
  }

  getPendingCount(): number {
    return this.queue.length;
  }

  isProcessingQueue(): boolean {
    return this.processing;
  }

  private generateId(): string {
    return "mut_" + Date.now() + "_" + Math.random().toString(36).slice(2, 9);
  }

  private calculateDelay(retries: number): number {
    const delay = BASE_DELAY_MS * Math.pow(2, retries);
    const jitter = Math.random() * 0.3 * delay;
    return Math.min(delay + jitter, MAX_DELAY_MS);
  }

  enqueue(
    type: SyncOperationType,
    method: "POST" | "PUT" | "DELETE",
    endpoint: string,
    payload: any
  ): string {
    const mutation: QueuedMutation = {
      id: this.generateId(),
      type,
      method,
      endpoint,
      payload,
      retries: 0,
      maxRetries: 5,
      nextAttempt: Date.now(),
      createdAt: Date.now(),
    };
    this.queue.push(mutation);
    this.persist();
    return mutation.id;
  }

  remove(id: string) {
    this.queue = this.queue.filter((m) => m.id !== id);
    this.persist();
  }

  private async processMutation(mutation: QueuedMutation): Promise<boolean> {
    try {
      let response: Response;
      const headers: Record<string, string> = {
        "Content-Type": "application/json",
      };

      const apiCall = async () => {
        switch (mutation.method) {
          case "POST":
            return libraryApi.post(mutation.endpoint, mutation.payload);
          case "PUT":
            return libraryApi.put(mutation.endpoint, mutation.payload);
          case "DELETE":
            return libraryApi.delete(mutation.endpoint);
          default:
            throw new Error("Unsupported method");
        }
      };

      await apiCall();
      return true;
    } catch (error: any) {
      // Don't retry on 4xx errors (client errors)
      if (error?.response?.status >= 400 && error?.response?.status < 500) {
        console.warn("Sync mutation failed with client error, not retrying:", error);
        return false; // Don't retry
      }
      throw error; // Will trigger retry logic
    }
  }

  private async processQueue() {
    if (this.processing || this.queue.length === 0) return;

    const now = Date.now();
    const readyMutations = this.queue.filter((m) => m.nextAttempt <= now);
    if (readyMutations.length === 0) return;

    this.processing = true;

    for (const mutation of readyMutations) {
      try {
        const success = await this.executeMutation(mutation);
        if (success) {
          this.remove(mutation.id);
        } else {
          // Client error - remove from queue
          this.remove(mutation.id);
        }
      } catch (error) {
        // Server error or network error - retry with backoff
        const mutationIndex = this.queue.findIndex((m) => m.id === mutation.id);
        if (mutationIndex === -1) continue; // Already removed

        const nextRetries = this.queue[mutationIndex].retries + 1;
        if (nextRetries >= 5) {
          console.error("Sync mutation max retries exceeded:", this.queue[mutationIndex]);
          this.queue.splice(mutationIndex, 1); // Give up
        } else {
          const delay = this.calculateDelay(nextRetries);
          this.queue[mutationIndex] = {
            ...this.queue[mutationIndex],
            retries: nextRetries,
            nextAttempt: Date.now() + delay,
          };
        }
        this.persist();
      }
    }
  }

  private async executeMutation(mutation: QueuedMutation): Promise<boolean> {
    try {
      const apiCall = async () => {
        switch (mutation.method) {
          case "POST":
            return libraryApi.post(mutation.endpoint, mutation.payload);
          case "PUT":
            return libraryApi.put(mutation.endpoint, mutation.payload);
          case "DELETE":
            return libraryApi.delete(mutation.endpoint);
          default:
            throw new Error("Unsupported method");
        }
      };

      await apiCall();
      return true;
    } catch (error: any) {
      // Don't retry on 4xx errors (client errors)
      if (error?.response?.status >= 400 && error?.response?.status < 500) {
        console.warn("Sync mutation failed with client error, not retrying:", error);
        return false; // Don't retry
      }
      throw error; // Will trigger retry logic
    }
  }

  forceSync() {
    this.queue.forEach((m) => {
      m.nextAttempt = Date.now();
    });
    this.persist();
  }

  clear() {
    this.queue = [];
    try {
      localStorage.removeItem("legalcase_sync_queue");
    } catch {
      /* ignore */
    }
    this.notifyListeners();
  }

  startProcessor() {
    if (this.intervalId) return;
    this.intervalId = setInterval(() => {
      this.processQueue().catch(console.error);
    }, 2000);
  }

  stopProcessor() {
    if (this.intervalId) {
      clearInterval(this.intervalId);
      this.intervalId = null;
    }
  }
}

// Singleton instance
export const syncQueue = new SyncQueue();

// React hook for components that need reactive queue state
export function useSyncQueue() {
  const [queue, setQueue] = React.useState(() => syncQueue.getQueue());
  const [isProcessing, setIsProcessing] = React.useState(false);

  React.useEffect(() => {
    const unsubscribe = syncQueue.subscribe((queue) => {
      setQueue(queue);
    });
    return unsubscribe;
  }, []);

  return {
    queue: syncQueue.getQueue(),
    pendingCount: syncQueue.getPendingCount(),
    isProcessing: syncQueue.isProcessingQueue(),
    forceSync: () => syncQueue.forceSync(),
    clearQueue: () => syncQueue.clear(),
  };
}

// Need React import for the hook
import React from "react";
