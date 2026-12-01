import {
  BarChart3, BookOpen, FileText, FolderOpen, History, Home, Landmark, Library, BrainCircuit,
  MessageSquareText, Newspaper, PenTool, Settings2, ShieldCheck, UserRound,
} from "lucide-react";

export const SERVICE_REGISTRY = [
  { id: "home", name: "Overview", description: "Your LegalCase workspace", keywords: "dashboard home", to: "/dashboard", Icon: Home },
  { id: "case_chat", name: "Case Chat", description: "Ask questions about a case", keywords: "cases matter evidence conversation", to: "/cases", Icon: MessageSquareText },
  { id: "knowledge_chat", name: "Knowledge Assistant", description: "Search indexed legal knowledge across the platform", keywords: "generic rag knowledge base judgments law", to: "/knowledge-chat", Icon: BrainCircuit },
  { id: "research", name: "Legal Research", description: "Search Indian law and legal sources", keywords: "judgment precedent statute authorities", to: "/research", Icon: Library },
  { id: "library", name: "Legal Library", description: "Browse judgments and legal materials", keywords: "judgments cases decisions books", to: "/library", Icon: BookOpen },
  { id: "editor", name: "Legal Editor", description: "Draft and edit legal documents", keywords: "draft drafting pleadings documents", to: "/drafting", Icon: PenTool },
  { id: "courtroom", name: "Courtroom", description: "Prepare and run courtroom sessions", keywords: "hearing oral advocacy moot", to: "/courtroom", Icon: Landmark },
  { id: "case_analysis", name: "Case Analysis", description: "Review case facts and documents", keywords: "analyze analysis matter", to: "/cases", Icon: BarChart3 },
  { id: "documents", name: "Documents", description: "Manage case documents", keywords: "files uploads records", to: "/documents", Icon: FileText },
  { id: "cases", name: "Cases", description: "Manage your matters", keywords: "matters case management", to: "/cases", Icon: FolderOpen },
  { id: "history", name: "History", description: "Review workspace activity", keywords: "activity chronology recent", to: "/history", Icon: History },
  { id: "profile", name: "Profile", description: "View your account profile", keywords: "account identity", to: "/profile", Icon: UserRound },
  { id: "settings", name: "Settings", description: "Manage security and preferences", keywords: "preferences security notifications", to: "/settings", Icon: Settings2 },
  { id: "news", name: "Legal News", description: "Latest Indian legal and judiciary updates", keywords: "news judiciary court legislation latest updates", to: "/dashboard#legal-news-heading", Icon: Newspaper },
  { id: "admin", name: "Admin Panel", description: "Platform analytics and management", keywords: "administration users system", to: "/workspace/admin", Icon: ShieldCheck, adminOnly: true },
] as const;

export function findServices(query: string, isAdmin: boolean) {
  const terms = query.toLocaleLowerCase().trim().split(/\s+/).filter(Boolean);
  return SERVICE_REGISTRY.filter((service) => (!("adminOnly" in service) || isAdmin) &&
    terms.every((term) => `${service.name} ${service.description} ${service.keywords}`.toLocaleLowerCase().includes(term)));
}
