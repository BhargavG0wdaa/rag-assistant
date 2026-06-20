import React, { useState } from 'react';
import { Bot, User, LogOut, MessageSquarePlus, BookOpen, Trash2 } from 'lucide-react';
import { SearchInput } from '../../../shared/components/SearchInput';
import { ProjectList } from './ProjectList';
import { ConfirmModal } from '../../../shared/components/ConfirmModal';
import { NewKBModal } from '../../../shared/components/NewKBModal';
import { useAppContext } from '../../../app/AppContext';
import './Sidebar.css';

export const Sidebar: React.FC = () => {
  const [searchQuery, setSearchQuery] = useState('');
  const [isNewKBModalOpen, setIsNewKBModalOpen] = useState(false);
  const [deleteGlobalChatModal, setDeleteGlobalChatModal] = useState<{ isOpen: boolean; chatId: string; chatTitle: string }>({
    isOpen: false,
    chatId: '',
    chatTitle: '',
  });

  const {
    projects,
    selectedProjectId,
    selectedChatId,
    selectProject,
    selectChat,
    createNewProject,
    createNewChat,
    deleteProject,
    deleteChat,
    createGlobalChat,
    globalChats,
    selectGlobalChat,
    deleteGlobalChat,
    user,
    logout,
  } = useAppContext();

  const handleDeleteGlobalChatClick = (e: React.MouseEvent, chatId: string, chatTitle: string) => {
    e.stopPropagation();
    setDeleteGlobalChatModal({ isOpen: true, chatId, chatTitle });
  };

  const handleConfirmDeleteGlobalChat = () => {
    deleteGlobalChat(deleteGlobalChatModal.chatId);
    setDeleteGlobalChatModal({ isOpen: false, chatId: '', chatTitle: '' });
  };

  const handleCreateKB = async (name: string) => {
    try {
      await createNewProject(name);
      setIsNewKBModalOpen(false);
    } catch (err) {
      console.error('Failed to create knowledge base:', err);
    }
  };

  return (
    <aside className="sidebar">
      {/* Header */}
      <div className="sidebar-header">
        <div className="sidebar-logo">
          <div className="sidebar-logo-icon">
            <Bot size={20} />
          </div>
          <div>
            <div className="sidebar-title">RAG Assistant</div>
            <div className="sidebar-subtitle">Knowledge-powered AI</div>
          </div>
        </div>
      </div>

      {/* Search */}
      <div className="sidebar-search">
        <SearchInput
          value={searchQuery}
          onChange={setSearchQuery}
          placeholder="Search chats & knowledge bases..."
        />
      </div>

      {/* New Knowledge Base Button */}
      <div className="sidebar-actions">
        <button className="new-kb-full-btn" onClick={() => setIsNewKBModalOpen(true)}>
          <BookOpen size={18} />
          New Knowledge Base
        </button>
      </div>

      {/* Knowledge Base Section */}
      <div className="sidebar-section">
        <div className="sidebar-section-header">
          <span className="sidebar-section-title">KNOWLEDGE BASES</span>
        </div>
        <div className="kb-list-container">
          <ProjectList
            projects={projects}
            selectedProjectId={selectedProjectId}
            selectedChatId={selectedChatId}
            onSelectProject={selectProject}
            onSelectChat={selectChat}
            onNewChat={createNewChat}
            onDeleteProject={deleteProject}
            onDeleteChat={deleteChat}
            searchQuery={searchQuery}
          />
        </div>
      </div>

      {/* Global Chats Section */}
      <div className="sidebar-section global-chats-section">
        <div className="sidebar-section-header">
          <span className="sidebar-section-title">CHATS</span>
        </div>
        <div className="sidebar-actions">
          <button className="new-chat-btn" onClick={createGlobalChat}>
            <MessageSquarePlus size={18} />
            New Chat
          </button>
        </div>
        {globalChats.length > 0 && (
          <div className="global-chats-list">
            {globalChats
              .filter((c) => c.title.toLowerCase().includes(searchQuery.toLowerCase()))
              .map((chat) => (
                <div key={chat.id} className="global-chat-item-wrapper">
                  <button
                    onClick={() => selectGlobalChat(chat.id)}
                    className={`global-chat-item ${chat.id === selectedChatId ? 'selected' : ''}`}
                  >
                    <span className="chat-icon">💬</span>
                    <span className="chat-title">{chat.title}</span>
                  </button>
                  <span
                    className="global-chat-delete-btn"
                    onClick={(e) => handleDeleteGlobalChatClick(e, chat.id, chat.title)}
                    title="Delete chat"
                  >
                    <Trash2 size={12} />
                  </span>
                </div>
              ))}
          </div>
        )}
      </div>

      {/* User Profile */}
      <div className="sidebar-footer">
        <div className="sidebar-user">
          <div className="sidebar-user-avatar">
            <User size={14} />
          </div>
          <div className="sidebar-user-info">
            <div className="sidebar-user-name">{user?.full_name ?? 'User'}</div>
            <div className="sidebar-user-email">{user?.email ?? ''}</div>
          </div>
          <button className="sidebar-logout-btn" onClick={logout} title="Logout">
            <LogOut size={16} />
          </button>
        </div>
      </div>

      <ConfirmModal
        isOpen={deleteGlobalChatModal.isOpen}
        onClose={() => setDeleteGlobalChatModal({ isOpen: false, chatId: '', chatTitle: '' })}
        onConfirm={handleConfirmDeleteGlobalChat}
        title="Delete Chat"
        message={`Are you sure you want to delete "${deleteGlobalChatModal.chatTitle}"? This action cannot be undone.`}
        confirmText="Delete"
        variant="danger"
      />

      <NewKBModal
        isOpen={isNewKBModalOpen}
        onClose={() => setIsNewKBModalOpen(false)}
        onConfirm={handleCreateKB}
      />
    </aside>
  );
};
