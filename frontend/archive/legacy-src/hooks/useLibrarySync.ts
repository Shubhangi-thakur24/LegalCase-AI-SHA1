import { useCallback, useEffect, useState } from "react";
import { syncQueue, useSyncQueue } from "@/services/syncQueue";

export function useLibrarySync() {
  const { queue, pendingCount, isProcessing, forceSync, clearQueue } = useSyncQueue();
  const [lastSyncStatus, setLastSyncStatus] = useState<"idle" | "syncing" | "error">("idle");

  // Update status when processing state changes
  useEffect(() => {
    if (isProcessing) {
      setLastSyncStatus("syncing");
    } else if (pendingCount === 0) {
      setLastSyncStatus("idle");
    }
  }, [isProcessing, pendingCount]);

  // Enqueue helpers for each operation type
  const enqueueBookmark = useCallback((
    method: "POST" | "DELETE",
    docId: string,
    payload?: any
  ) => {
    const endpoint = method === "DELETE" 
      ? `/api/v1/library/bookmarks/${docId}` 
      : "/api/v1/library/bookmarks";
    return syncQueue.enqueue("bookmark", method, endpoint, payload);
  }, []);

  const enqueueHighlight = useCallback((
    method: "POST" | "PUT" | "DELETE",
    highlightId: string | undefined,
    payload: any
  ) => {
    const endpoint = method === "DELETE"
      ? `/api/v1/library/highlights/${highlightId}`
      : method === "PUT"
        ? `/api/v1/library/highlights/${highlightId}`
        : "/api/v1/library/highlights";
    return syncQueue.enqueue("highlight", method, endpoint, payload);
  }, []);

  const enqueueNote = useCallback((
    method: "POST" | "PUT" | "DELETE",
    noteId: string | undefined,
    payload: any
  ) => {
    const endpoint = method === "DELETE"
      ? `/api/v1/library/notes/${noteId}`
      : method === "PUT"
        ? `/api/v1/library/notes/${noteId}`
        : "/api/v1/library/notes";
    return syncQueue.enqueue("note", method, endpoint, payload);
  }, []);

  const enqueueCollection = useCallback((
    method: "POST" | "PUT" | "DELETE",
    collectionId: string | undefined,
    payload: any
  ) => {
    const endpoint = method === "DELETE"
      ? `/api/v1/library/collections/${collectionId}`
      : method === "PUT"
        ? `/api/v1/library/collections/${collectionId}`
        : "/api/v1/library/collections";
    return syncQueue.enqueue("collection", method, endpoint, payload);
  }, []);

  const enqueueProgress = useCallback((
    docId: string,
    payload: any
  ) => {
    return syncQueue.enqueue("progress", "POST", "/api/v1/library/progress", { ...payload, docId });
  }, []);

  const enqueueHistory = useCallback((
    payload: any
  ) => {
    return syncQueue.enqueue("history", "POST", "/api/v1/library/history", payload);
  }, []);

  return {
    queue,
    pendingCount,
    isProcessing,
    lastSyncStatus: pendingCount > 0 ? "syncing" : "idle",
    enqueueBookmark,
    enqueueHighlight,
    enqueueNote,
    enqueueCollection,
    enqueueProgress,
    enqueueHistory,
    forceSync,
    clearQueue,
  };
}
