import React from 'react';
import type { Project } from '../../../shared/types';
import { ProjectItem } from './ProjectItem';
import { ChatHistoryList } from './ChatHistoryList';

interface ProjectListProps {
  projects: Project[];
  selectedProjectId: string | null;
  selectedChatId: string | null;
  onSelectProject: (projectId: string) => void;
  onSelectChat: (chatId: string) => void;
  onNewChat: (projectId: string) => void;
  onDeleteProject: (projectId: string) => void;
  onDeleteChat: (chatId: string) => void;
  searchQuery: string;
}

function groupProjectsByDate(projects: Project[]) {
  const today = new Date();
  today.setHours(0, 0, 0, 0);

  const groups: { label: string; projects: Project[] }[] = [];
  const todayProjects = projects.filter((p) => new Date(p.createdAt) >= today);
  const earlierProjects = projects.filter((p) => new Date(p.createdAt) < today);

  if (todayProjects.length > 0) groups.push({ label: 'TODAY', projects: todayProjects });
  if (earlierProjects.length > 0) groups.push({ label: 'EARLIER', projects: earlierProjects });

  return groups;
}

export const ProjectList: React.FC<ProjectListProps> = ({
  projects,
  selectedProjectId,
  selectedChatId,
  onSelectProject,
  onSelectChat,
  onNewChat,
  onDeleteProject,
  onDeleteChat,
  searchQuery,
}) => {
  const filtered = projects.filter((p) =>
    p.name.toLowerCase().includes(searchQuery.toLowerCase())
  );
  const groups = groupProjectsByDate(filtered);

  return (
    <div style={containerStyle}>
      {groups.map((group) => (
        <div key={group.label}>
          <div style={labelStyle}>{group.label}</div>
          {group.projects.map((project) => (
            <ProjectItem
              key={project.id}
              id={project.id}
              name={project.name}
              isSelected={project.id === selectedProjectId}
              isExpanded={project.id === selectedProjectId}
              onClick={() => onSelectProject(project.id)}
              onDelete={onDeleteProject}
            >
              <ChatHistoryList
                chats={project.chats.map((c) => ({ id: c.id, title: c.title }))}
                selectedChatId={selectedChatId}
                onSelectChat={onSelectChat}
                onNewChat={() => onNewChat(project.id)}
                onDeleteChat={onDeleteChat}
              />
            </ProjectItem>
          ))}
        </div>
      ))}
      {filtered.length === 0 && (
        <div style={{ padding: '16px', color: 'var(--text-muted)', fontSize: 'var(--font-size-sm)', textAlign: 'center' }}>
          No knowledge bases found
        </div>
      )}
    </div>
  );
};

const containerStyle: React.CSSProperties = {
  flex: 1,
  overflowY: 'auto',
  display: 'flex',
  flexDirection: 'column',
  gap: '4px',
};

const labelStyle: React.CSSProperties = {
  fontSize: 'var(--font-size-xs)',
  fontWeight: 600,
  color: 'var(--text-muted)',
  padding: '8px 12px 4px',
  letterSpacing: '0.05em',
};
