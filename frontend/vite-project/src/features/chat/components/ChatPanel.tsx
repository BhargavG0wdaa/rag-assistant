import React from 'react';
import { ChatHeader } from './ChatHeader';
import { MessageList } from './MessageList';
import { ChatInput } from './ChatInput';
import { useAppContext } from '../../../app/AppContext';
import { AlertCircle, X } from 'lucide-react';
import './ChatPanel.css';

export const ChatPanel: React.FC = () => {
  const { getSelectedChat, sendMessage, isSending, chatError, clearChatError } = useAppContext();
  const chat = getSelectedChat();

  return (
    <section className="chat-panel">
      <ChatHeader />
      <div className="chat-body">
        {chatError && (
          <div className="chat-error-banner">
            <AlertCircle size={16} />
            <span>{chatError}</span>
            <button className="chat-error-dismiss" onClick={clearChatError}>
              <X size={14} />
            </button>
          </div>
        )}
        {chat ? (
          <>
            <MessageList messages={chat.messages} />
            {isSending && chat.messages[chat.messages.length - 1]?.content === '' && (
              <div className="typing-indicator">
                <span className="typing-dot" />
                <span className="typing-dot" />
                <span className="typing-dot" />
              </div>
            )}
          </>
        ) : (
          <div className="chat-empty">
            <p>Select a project or create a new one to start chatting.</p>
          </div>
        )}
      </div>
      <ChatInput onSendMessage={sendMessage} disabled={isSending} />
    </section>
  );
};
