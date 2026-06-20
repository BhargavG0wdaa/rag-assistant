import React, { createContext, useContext, useState, useCallback, useEffect } from 'react';
import type { Project, Chat, Message, GlobalChat } from '../shared/types';
import { dataApi, chatApi } from '../services/api';
import type { UserOut, ChatAttachment } from '../services/api';
import type { ProjectOut, ConversationOut, MessageOut, GlobalConversationOut } from '../services/api';

interface AppState {
  projects: Project[];
  selectedProjectId: string | null;
  selectedChatId: string | null;
  isKBVisible: boolean;
  loading: boolean;
  loadingProject: boolean;
  loadingChat: boolean;
  isSending: boolean;
  chatError: string | null;
  user: UserOut | null;
  logout: () => void;
  selectProject: (projectId: string) => void;
  selectChat: (chatId: string) => void;
  createNewProject: (name: string) => Promise<void>;
  createNewChat: (projectId: string) => void;
  sendMessage: (content: string, modelId?: string, attachments?: ChatAttachment[]) => void;
  toggleKB: () => void;
  getSelectedProject: () => Project | undefined;
  getSelectedChat: () => Chat | undefined;
  renameProject: (projectId: string, newName: string) => Promise<void>;
  deleteProject: (projectId: string) => Promise<void>;
  deleteChat: (chatId: string) => Promise<void>;
  incrementKB: (projectId: string) => Promise<void>;
  clearChatError: () => void;
  // Global chat functionality
  globalChats: GlobalChat[];
  createGlobalChat: () => void;
  selectGlobalChat: (chatId: string) => void;
  getSelectedGlobalChat: () => GlobalChat | undefined;
  deleteGlobalChat: (chatId: string) => Promise<void>;
}

const AppContext = createContext<AppState | null>(null);

export const useAppContext = () => {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useAppContext must be used within AppProvider');
  return ctx;
};

// ── Helpers to convert API types → local types ───────────────
function toProject(p: ProjectOut, chats: Chat[] = []): Project {
  return {
    id: String(p.id),
    name: p.name,
    kb: p.kb ?? 0,
    createdAt: new Date(p.created_at),
    chats,
  };
}

function toChat(c: ConversationOut, messages: Message[] = []): Chat {
  return {
    id: String(c.id),
    projectId: String(c.project_id),
    title: c.title,
    messages,
    createdAt: new Date(c.created_at),
  };
}

function toMessage(m: MessageOut): Message {
  return {
    id: String(m.id),
    role: m.role,
    content: m.content,
    timestamp: new Date(m.created_at),
  };
}

function toGlobalChat(c: GlobalConversationOut, messages: Message[] = []): GlobalChat {
  return {
    id: String(c.id),
    title: c.title,
    messages,
    createdAt: new Date(c.created_at),
  };
}

interface AppProviderProps {
  children: React.ReactNode;
  user: UserOut | null;
  logout: () => void;
}

export const AppProvider: React.FC<AppProviderProps> = ({ children, user, logout }) => {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string | null>(null);
  const [selectedChatId, setSelectedChatId] = useState<string | null>(null);
  const [isKBVisible, setIsKBVisible] = useState(false);
  const [loading, setLoading] = useState(true);
  const [isSending, setIsSending] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);
  const [globalChats, setGlobalChats] = useState<GlobalChat[]>([]);
  const [loadingProject, setLoadingProject] = useState(false);
  const [loadingChat, setLoadingChat] = useState(false);

  // ── Load projects and global chats on mount ─────────────────
  useEffect(() => {
    Promise.all([
      dataApi.getProjects(),
      dataApi.getGlobalConversations(),
    ])
      .then(([apiProjects, apiGlobalChats]) => {
        setProjects(apiProjects.map((p) => toProject(p)));
        setGlobalChats(apiGlobalChats.map((c) => toGlobalChat(c)));
      })
      .catch((err) => console.error('Failed to load data:', err))
      .finally(() => setLoading(false));
  }, []);

  // ── Select project → fetch its conversations ──────────────
  const selectProject = useCallback(
    async (projectId: string) => {
      setSelectedProjectId(projectId);
      setSelectedChatId(null);
      setIsKBVisible(true);
      setLoadingProject(true);

      try {
        const convs = await dataApi.getConversations(projectId);
        const chats = convs.map((c) => toChat(c));

        setProjects((prev) =>
          prev.map((p) => (p.id === projectId ? { ...p, chats } : p))
        );

        if (chats.length > 0) {
          setSelectedChatId(chats[0].id);
        } else {
          setSelectedChatId(null);
        }
      } catch (err) {
        console.error('Failed to load conversations:', err);
      } finally {
        setLoadingProject(false);
      }
    },
    [projects]
  );

  // ── Select chat → fetch its messages ───────────────────────
  const selectChat = useCallback(
    async (chatId: string) => {
      setSelectedChatId(chatId);
      setLoadingChat(true);

      // Find the chat to check if messages already loaded
      for (const p of projects) {
        const chat = p.chats.find((c) => c.id === chatId);
        if (chat) {
          if (chat.messages.length > 0) {
            setLoadingChat(false);
            return;
          }

          try {
            const msgs = await dataApi.getMessages(chatId);
            const messages = msgs.map(toMessage);

            setProjects((prev) =>
              prev.map((proj) => ({
                ...proj,
                chats: proj.chats.map((c) =>
                  c.id === chatId ? { ...c, messages } : c
                ),
              }))
            );
          } catch (err) {
            console.error('Failed to load messages:', err);
          } finally {
            setLoadingChat(false);
          }
          break;
        }
      }
      setLoadingChat(false);
    },
    [projects]
  );

  // ── Create new knowledge base ──────────────────────────────
  const createNewProject = useCallback(async (name: string) => {
    const apiProject = await dataApi.createProject(name);
    const newProject = toProject(apiProject);

    setProjects((prev) => [newProject, ...prev]);
    setSelectedProjectId(newProject.id);
    setSelectedChatId(null);
    setIsKBVisible(true);
  }, []);

  // ── Create new chat (conversation) ─────────────────────────
  const createNewChat = useCallback(
    async (projectId: string) => {
      try {
        const apiConv = await dataApi.createConversation(projectId, 'New Chat');
        const newChat = toChat(apiConv);

        setProjects((prev) =>
          prev.map((p) =>
            p.id === projectId ? { ...p, chats: [newChat, ...p.chats] } : p
          )
        );
        setSelectedChatId(newChat.id);
      } catch (err) {
        console.error('Failed to create conversation:', err);
      }
    },
    []
  );

  // ── Send message (streaming) ────────────────────────────────
  const sendMessage = useCallback(
    async (content: string, modelId?: string, attachments?: ChatAttachment[]) => {
      // Auto-create a conversation if none is selected
      let activeChatId = selectedChatId;
      let activeProjectId = selectedProjectId;

      if (!activeChatId) {
        try {
          if (activeProjectId) {
            // KB selected but no chat → create a new chat in that KB
            const apiConv = await dataApi.createConversation(activeProjectId, 'New Chat');
            const newChat = toChat(apiConv);
            setProjects((prev) =>
              prev.map((p) =>
                p.id === activeProjectId ? { ...p, chats: [newChat, ...p.chats] } : p
              )
            );
            activeChatId = newChat.id;
            setSelectedChatId(newChat.id);
          } else {
            // No project, no chat → create a new global chat
            const apiChat = await dataApi.createGlobalConversation('New Chat');
            const newGlobalChat = toGlobalChat(apiChat);
            setGlobalChats((prev) => [newGlobalChat, ...prev]);
            activeChatId = newGlobalChat.id;
            activeProjectId = null;
            setSelectedProjectId(null);
            setSelectedChatId(newGlobalChat.id);
            setIsKBVisible(false);
          }
        } catch (err) {
          console.error('Failed to auto-create conversation:', err);
          return;
        }
      }

      if (!activeChatId) return;

      const chosenModel = modelId || 'groq/llama-3.3-70b-versatile';
      const isGlobalChat = !activeProjectId;

      setChatError(null);
      setIsSending(true);

      try {
        // ── 1. Save user message to DB & update state ──
        let userMsg: Message;
        let isFirstMessage = false;

        if (isGlobalChat) {
          const chat = globalChats.find((c) => c.id === activeChatId);
          isFirstMessage = !chat || chat.messages.length === 0;

          const apiUserMsg = await dataApi.createGlobalMessage(activeChatId, 'user', content);
          userMsg = toMessage(apiUserMsg);
          // Attach attachment info to the local message for UI display
          if (attachments && attachments.length > 0) {
            userMsg.attachments = attachments.map((a) => ({
              type: a.type,
              filename: a.filename,
              url: a.url,
            }));
          }

          setGlobalChats((prev) =>
            prev.map((c) =>
              c.id === activeChatId
                ? { ...c, messages: [...c.messages, userMsg] }
                : c
            )
          );
        } else {
          // Find if this is the first message in the project chat
          const project = projects.find((p) => p.id === activeProjectId);
          const chat = project?.chats.find((c) => c.id === activeChatId);
          isFirstMessage = !chat || chat.messages.length === 0;

          const apiUserMsg = await dataApi.createMessage(activeChatId, 'user', content);
          userMsg = toMessage(apiUserMsg);
          // Attach attachment info to the local message for UI display
          if (attachments && attachments.length > 0) {
            userMsg.attachments = attachments.map((a) => ({
              type: a.type,
              filename: a.filename,
              url: a.url,
            }));
          }

          setProjects((prev) =>
            prev.map((p) =>
              p.id === activeProjectId
                ? {
                    ...p,
                    chats: p.chats.map((c) =>
                      c.id === activeChatId
                        ? { ...c, messages: [...c.messages, userMsg] }
                        : c
                    ),
                  }
                : p
            )
          );
        }

        // ── 2. Auto-rename conversation on first message ──
        if (isFirstMessage && content.trim()) {
          const autoTitle = content.length > 40 ? content.slice(0, 40) + '…' : content;
          try {
            if (isGlobalChat) {
              await dataApi.updateGlobalConversation(activeChatId, autoTitle);
              setGlobalChats((prev) =>
                prev.map((c) =>
                  c.id === activeChatId ? { ...c, title: autoTitle } : c
                )
              );
            } else {
              await dataApi.updateConversation(activeChatId, autoTitle);
              setProjects((prev) =>
                prev.map((p) =>
                  p.id === activeProjectId
                    ? {
                        ...p,
                        chats: p.chats.map((c) =>
                          c.id === activeChatId ? { ...c, title: autoTitle } : c
                        ),
                      }
                    : p
                )
              );
            }
          } catch {
            // Non-critical: title update failure shouldn't block chat
          }
        }

        // ── 3. Add placeholder assistant message for streaming ──
        const tempBotId = `streaming-${Date.now()}`;
        const placeholderMsg: Message = {
          id: tempBotId,
          role: 'assistant',
          content: '',
          timestamp: new Date(),
        };

        if (isGlobalChat) {
          setGlobalChats((prev) =>
            prev.map((c) =>
              c.id === activeChatId
                ? { ...c, messages: [...c.messages, placeholderMsg] }
                : c
            )
          );
        } else {
          setProjects((prev) =>
            prev.map((p) =>
              p.id === activeProjectId
                ? {
                    ...p,
                    chats: p.chats.map((c) =>
                      c.id === activeChatId
                        ? { ...c, messages: [...c.messages, placeholderMsg] }
                        : c
                    ),
                  }
                : p
            )
          );
        }

        // ── 4. Stream tokens from backend ──
        let fullReply = '';

        const streamBody = {
          model_id: chosenModel,
          message: content,
          conversation_id: activeChatId,
          project_id: isGlobalChat ? undefined : (activeProjectId || undefined),
          attachments:
            !isGlobalChat && attachments && attachments.length > 0
              ? attachments
              : undefined,
        };

        await chatApi.completeStream(
          streamBody,
          // onToken
          (token: string) => {
            fullReply += token;
            const updatedContent = fullReply;

            if (isGlobalChat) {
              setGlobalChats((prev) =>
                prev.map((c) =>
                  c.id === activeChatId
                    ? {
                        ...c,
                        messages: c.messages.map((m) =>
                          m.id === tempBotId
                            ? { ...m, content: updatedContent }
                            : m
                        ),
                      }
                    : c
                )
              );
            } else {
              setProjects((prev) =>
                prev.map((p) =>
                  p.id === activeProjectId
                    ? {
                        ...p,
                        chats: p.chats.map((c) =>
                          c.id === activeChatId
                            ? {
                                ...c,
                                messages: c.messages.map((m) =>
                                  m.id === tempBotId
                                    ? { ...m, content: updatedContent }
                                    : m
                                ),
                              }
                            : c
                        ),
                      }
                    : p
                )
              );
            }
          },
          // onDone
          async () => {
            // Save the complete assistant reply to DB
            try {
              if (isGlobalChat) {
                const apiAssistantMsg = await dataApi.createGlobalMessage(
                  activeChatId,
                  'assistant',
                  fullReply
                );
                const savedMsg = toMessage(apiAssistantMsg);

                // Replace temp message with saved message
                setGlobalChats((prev) =>
                  prev.map((c) =>
                    c.id === activeChatId
                      ? {
                          ...c,
                          messages: c.messages.map((m) =>
                            m.id === tempBotId ? savedMsg : m
                          ),
                        }
                      : c
                  )
                );
              } else {
                const apiAssistantMsg = await dataApi.createMessage(
                  activeChatId,
                  'assistant',
                  fullReply
                );
                const savedMsg = toMessage(apiAssistantMsg);

                setProjects((prev) =>
                  prev.map((p) =>
                    p.id === activeProjectId
                      ? {
                          ...p,
                          chats: p.chats.map((c) =>
                            c.id === activeChatId
                              ? {
                                  ...c,
                                  messages: c.messages.map((m) =>
                                    m.id === tempBotId ? savedMsg : m
                                  ),
                                }
                              : c
                          ),
                        }
                      : p
                  )
                );
              }
            } catch (err) {
              console.error('Failed to save assistant message:', err);
            }
            setIsSending(false);
          },
          // onError
          (errMsg: string) => {
            setChatError(errMsg);
            // Remove the empty placeholder on error
            if (isGlobalChat) {
              setGlobalChats((prev) =>
                prev.map((c) =>
                  c.id === activeChatId
                    ? {
                        ...c,
                        messages: c.messages.filter((m) => m.id !== tempBotId),
                      }
                    : c
                )
              );
            } else {
              setProjects((prev) =>
                prev.map((p) =>
                  p.id === activeProjectId
                    ? {
                        ...p,
                        chats: p.chats.map((c) =>
                          c.id === activeChatId
                            ? {
                                ...c,
                                messages: c.messages.filter(
                                  (m) => m.id !== tempBotId
                                ),
                              }
                            : c
                        ),
                      }
                    : p
                )
              );
            }
            setIsSending(false);
          }
        );
      } catch (err) {
        const errMessage = err instanceof Error ? err.message : 'Failed to send message';
        setChatError(errMessage);
        console.error('Failed to send message:', err);
        setIsSending(false);
      }
    },
    [selectedProjectId, selectedChatId, projects, globalChats]
  );

  const getSelectedProject = useCallback(() => {
    return projects.find((p) => p.id === selectedProjectId);
  }, [projects, selectedProjectId]);

  const getSelectedChat = useCallback(() => {
    // Check if it's a global chat first
    if (!selectedProjectId && selectedChatId) {
      const globalChat = globalChats.find((c) => c.id === selectedChatId);
      if (globalChat) {
        // Return a Chat-compatible object
        return {
          id: globalChat.id,
          projectId: '',
          title: globalChat.title,
          messages: globalChat.messages,
          createdAt: globalChat.createdAt,
        };
      }
    }
    // Otherwise, look in project chats
    const project = projects.find((p) => p.id === selectedProjectId);
    return project?.chats.find((c) => c.id === selectedChatId);
  }, [projects, globalChats, selectedProjectId, selectedChatId]);

  const renameProject = useCallback(async (projectId: string, newName: string) => {
    try {
      await dataApi.updateProject(projectId, newName);
      setProjects((prev) =>
        prev.map((p) => (p.id === projectId ? { ...p, name: newName } : p))
      );
    } catch (err) {
      console.error('Failed to rename project:', err);
    }
  }, []);

  // ── Create global chat ─────────────────────────────────────
  const createGlobalChat = useCallback(async () => {
    try {
      const apiChat = await dataApi.createGlobalConversation('New Chat');
      const newChat = toGlobalChat(apiChat);

      setGlobalChats((prev) => [newChat, ...prev]);
      setSelectedProjectId(null);
      setSelectedChatId(newChat.id);
      setIsKBVisible(false);
    } catch (err) {
      console.error('Failed to create global chat:', err);
    }
  }, []);

  // ── Select global chat ─────────────────────────────────────
  const selectGlobalChat = useCallback(
    async (chatId: string) => {
      setSelectedProjectId(null);
      setSelectedChatId(chatId);
      setIsKBVisible(false);
      setLoadingChat(true);

      // Find the chat and check if messages already loaded
      const chat = globalChats.find((c) => c.id === chatId);
      if (chat && chat.messages.length > 0) {
        setLoadingChat(false);
        return;
      }

      try {
        const msgs = await dataApi.getGlobalMessages(chatId);
        const messages = msgs.map(toMessage);

        setGlobalChats((prev) =>
          prev.map((c) =>
            c.id === chatId ? { ...c, messages } : c
          )
        );
      } catch (err) {
        console.error('Failed to load global chat messages:', err);
      } finally {
        setLoadingChat(false);
      }
    },
    [globalChats]
  );

  const getSelectedGlobalChat = useCallback(() => {
    return globalChats.find((c) => c.id === selectedChatId);
  }, [globalChats, selectedChatId]);

  return (
    <AppContext.Provider
      value={{
        projects,
        selectedProjectId,
        user,
        logout,
        selectedChatId,
        isKBVisible,
        loading,
        loadingProject,
        loadingChat,
        isSending,
        chatError,
        selectProject,
        selectChat,
        createNewProject,
        createNewChat,
        sendMessage,
        toggleKB: () => setIsKBVisible((v) => !v),
        getSelectedProject,
        getSelectedChat,
        renameProject,
        clearChatError: () => setChatError(null),
        deleteProject: async (projectId: string) => {
          try {
            await dataApi.deleteProject(projectId);
            setProjects((prev) => prev.filter((p) => p.id !== projectId));
            if (selectedProjectId === projectId) {
              setSelectedProjectId(null);
              setSelectedChatId(null);
              setIsKBVisible(false);
            }
          } catch (err) {
            console.error('Failed to delete project:', err);
          }
        },
        deleteChat: async (chatId: string) => {
          try {
            await dataApi.deleteConversation(chatId);
            setProjects((prev) =>
              prev.map((p) => ({
                ...p,
                chats: p.chats.filter((c) => c.id !== chatId),
              }))
            );
            if (selectedChatId === chatId) {
              setSelectedChatId(null);
            }
          } catch (err) {
            console.error('Failed to delete chat:', err);
          }
        },
        incrementKB: async (projectId: string) => {
          try {
            const updated = await dataApi.incrementKB(projectId);
            setProjects((prev) =>
              prev.map((p) => (p.id === projectId ? { ...p, kb: updated.kb } : p))
            );
          } catch (err) {
            console.error('Failed to increment KB:', err);
          }
        },
        // Global chat functionality
        globalChats,
        createGlobalChat,
        selectGlobalChat,
        getSelectedGlobalChat,
        deleteGlobalChat: async (chatId: string) => {
          try {
            await dataApi.deleteGlobalConversation(chatId);
            setGlobalChats((prev) => prev.filter((c) => c.id !== chatId));
            if (selectedChatId === chatId) {
              setSelectedChatId(null);
            }
          } catch (err) {
            console.error('Failed to delete global chat:', err);
          }
        },
      }}
    >
      {children}
    </AppContext.Provider>
  );
};
