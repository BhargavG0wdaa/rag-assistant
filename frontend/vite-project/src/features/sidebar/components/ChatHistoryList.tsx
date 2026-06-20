import React, { useState } from 'react';
import { Trash2 } from 'lucide-react';
import { ConfirmModal } from '../../../shared/components/ConfirmModal';

interface ChatHistoryListProps {
  chats: { id: string; title: string }[];
  selectedChatId: string | null;
  onSelectChat: (chatId: string) => void;
  onNewChat: () => void;
  onDeleteChat?: (chatId: string) => void;
}

export const ChatHistoryList: React.FC<ChatHistoryListProps> = ({
  chats,
  selectedChatId,
  onSelectChat,
  onNewChat,
  onDeleteChat,
}) => {
  const [deleteModal, setDeleteModal] = useState<{ isOpen: boolean; chatId: string; chatTitle: string }>({
    isOpen: false,
    chatId: '',
    chatTitle: '',
  });

  const handleDeleteClick = (e: React.MouseEvent, chatId: string, chatTitle: string) => {
    e.stopPropagation();
    setDeleteModal({ isOpen: true, chatId, chatTitle });
  };

  const handleConfirmDelete = () => {
    onDeleteChat?.(deleteModal.chatId);
    setDeleteModal({ isOpen: false, chatId: '', chatTitle: '' });
  };

  return (
    <>
      <div style={containerStyle}>
        <button onClick={onNewChat} style={newChatBtnStyle}>
          + New Chat
        </button>
        {chats.map((chat) => (
          <div key={chat.id} className="chat-item-wrapper" style={chatWrapperStyle}>
            <button
              onClick={() => onSelectChat(chat.id)}
              style={{
                ...chatItemStyle,
                background: chat.id === selectedChatId ? 'var(--bg-surface-hover)' : 'transparent',
                color: chat.id === selectedChatId ? 'var(--text-primary)' : 'var(--text-muted)',
              }}
            >
              <span style={{ fontSize: 'var(--font-size-xs)' }}>💬</span>
              <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', flex: 1 }}>
                {chat.title}
              </span>
            </button>
            {onDeleteChat && (
              <span
                className="chat-delete-btn"
                onClick={(e) => handleDeleteClick(e, chat.id, chat.title)}
                title="Delete chat"
                style={deleteBtnStyle}
              >
                <Trash2 size={12} />
              </span>
            )}
          </div>
        ))}
      </div>

      <ConfirmModal
        isOpen={deleteModal.isOpen}
        onClose={() => setDeleteModal({ isOpen: false, chatId: '', chatTitle: '' })}
        onConfirm={handleConfirmDelete}
        title="Delete Chat"
        message={`Are you sure you want to delete "${deleteModal.chatTitle}"? This action cannot be undone.`}
        confirmText="Delete"
        variant="danger"
      />
    </>
  );
};

const containerStyle: React.CSSProperties = {
  display: 'flex',
  flexDirection: 'column',
  gap: '2px',
  paddingLeft: '12px',
  marginTop: '4px',
  borderLeft: '2px solid var(--border-light)',
  marginLeft: '12px',
};

const newChatBtnStyle: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: '6px',
  padding: '4px 8px',
  fontSize: 'var(--font-size-xs)',
  color: 'var(--accent-blue)',
  background: 'transparent',
  border: 'none',
  borderRadius: 'var(--radius-sm)',
  cursor: 'pointer',
  textAlign: 'left',
  fontWeight: 500,
};

const chatWrapperStyle: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  position: 'relative',
};

const chatItemStyle: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: '6px',
  padding: '4px 8px',
  fontSize: 'var(--font-size-xs)',
  border: 'none',
  borderRadius: 'var(--radius-sm)',
  cursor: 'pointer',
  textAlign: 'left',
  flex: 1,
  transition: 'background var(--transition-fast)',
};

const deleteBtnStyle: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  width: '20px',
  height: '20px',
  color: 'var(--text-muted)',
  cursor: 'pointer',
  borderRadius: 'var(--radius-sm)',
  opacity: 0,
  transition: 'all 0.15s ease',
};
