/* ===== Shared Type Definitions ===== */

export interface Project {
  id: string;
  name: string;
  kb: number;
  subtitle?: string;
  createdAt: Date;
  chats: Chat[];
}

export interface Chat {
  id: string;
  projectId: string;
  title: string;
  messages: Message[];
  createdAt: Date;
}

export interface GlobalChat {
  id: string;
  title: string;
  messages: Message[];
  createdAt: Date;
}

export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
  attachments?: { type: 'pdf' | 'link'; filename?: string; url?: string }[];
}

export interface KnowledgeStep {
  id: number;
  label: string;
  isActive: boolean;
  isCompleted: boolean;
}
