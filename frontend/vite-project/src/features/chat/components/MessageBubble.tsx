import React from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { FileText, ExternalLink } from 'lucide-react';
import { Avatar } from '../../../shared/components/Avatar';
import type { Message } from '../../../shared/types';

interface MessageBubbleProps {
  message: Message;
}

export const MessageBubble: React.FC<MessageBubbleProps> = ({ message }) => {
  const isUser = message.role === 'user';
  const attachments = message.attachments;

  return (
    <div className={`message-row ${isUser ? 'message-row-user' : 'message-row-bot'}`}>
      {!isUser && <Avatar type="bot" size={32} />}
      <div className={`message-bubble ${isUser ? 'message-bubble-user' : 'message-bubble-bot'}`}>
        {/* Attachment chips (shown above message text for user) */}
        {isUser && attachments && attachments.length > 0 && (
          <div className="message-attachments">
            {attachments.map((att, i) =>
              att.type === 'pdf' ? (
                <span key={i} className="attachment-chip attachment-chip-pdf">
                  <FileText size={14} />
                  <span className="attachment-chip-label">{att.filename || 'PDF'}</span>
                </span>
              ) : (
                <a
                  key={i}
                  className="attachment-chip attachment-chip-link"
                  href={att.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  onClick={(e) => e.stopPropagation()}
                >
                  <ExternalLink size={14} />
                  <span className="attachment-chip-label">
                    {att.url ? new URL(att.url).hostname : 'Link'}
                  </span>
                </a>
              )
            )}
          </div>
        )}

        {isUser ? (
          <p>{message.content}</p>
        ) : (
          <div className="message-content markdown-body">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {message.content}
            </ReactMarkdown>
          </div>
        )}
      </div>
      {isUser && <Avatar type="user" size={32} />}
    </div>
  );
};
