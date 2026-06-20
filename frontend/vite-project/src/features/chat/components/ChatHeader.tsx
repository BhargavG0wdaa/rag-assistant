import React from 'react';
import { Sparkles, PanelRightClose, PanelRightOpen, BookOpen } from 'lucide-react';
import { useAppContext } from '../../../app/AppContext';

export const ChatHeader: React.FC = () => {
  const { getSelectedProject, getSelectedGlobalChat, isKBVisible, toggleKB, selectedProjectId, selectedChatId } = useAppContext();
  const project = getSelectedProject();
  const globalChat = getSelectedGlobalChat();
  const kbDone = (project?.kb ?? 0) >= 1;

  // Determine header title
  let headerTitle = 'Select a project or start a chat';
  if (selectedProjectId && project) {
    headerTitle = project.name;
  } else if (!selectedProjectId && selectedChatId && globalChat) {
    headerTitle = globalChat.title;
  }

  return (
    <header className="chat-header">
      <div className="chat-header-left">
        <span className="chat-header-dot" />
        <h2 className="chat-header-title">{headerTitle}</h2>
      </div>
      <div className="chat-header-right">
        {selectedProjectId && (
          <div className={`chat-header-badge ${kbDone ? 'chat-header-badge--active' : 'chat-header-badge--insert'}`}>
            {kbDone ? <Sparkles size={14} /> : <BookOpen size={14} />}
            {kbDone ? 'Knowledge Base Active' : 'Insert Knowledge Base'}
          </div>
        )}
        {selectedProjectId && (
          <button
            className="kb-toggle-btn"
            onClick={toggleKB}
            title={isKBVisible ? 'Hide Knowledge Builder' : 'Show Knowledge Builder'}
          >
            {isKBVisible ? <PanelRightClose size={18} /> : <PanelRightOpen size={18} />}
          </button>
        )}
      </div>
    </header>
  );
};
