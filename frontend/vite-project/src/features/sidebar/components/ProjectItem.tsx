import React, { useState } from 'react';
import { MessageSquare, ChevronRight, Trash2 } from 'lucide-react';
import { ConfirmModal } from '../../../shared/components/ConfirmModal';

interface ProjectItemProps {
  id: string;
  name: string;
  subtitle?: string;
  isSelected: boolean;
  isExpanded: boolean;
  onClick: () => void;
  onDelete?: (id: string) => void;
  children?: React.ReactNode;
}

export const ProjectItem: React.FC<ProjectItemProps> = ({
  id,
  name,
  subtitle,
  isSelected,
  isExpanded,
  onClick,
  onDelete,
  children,
}) => {
  const [showDeleteModal, setShowDeleteModal] = useState(false);

  const handleDeleteClick = (e: React.MouseEvent) => {
    e.stopPropagation();
    setShowDeleteModal(true);
  };

  const handleConfirmDelete = () => {
    onDelete?.(id);
  };

  return (
    <>
      <div style={{ marginBottom: '2px' }} className="project-item-wrapper">
        <button
          onClick={onClick}
          style={{
            ...itemStyle,
            background: isSelected ? 'var(--bg-surface)' : 'transparent',
            borderLeft: isSelected ? '3px solid var(--accent-blue)' : '3px solid transparent',
          }}
        >
          <MessageSquare size={14} style={{ color: 'var(--text-muted)', flexShrink: 0 }} />
          <div style={{ flex: 1, overflow: 'hidden' }}>
            <div
              style={{
                fontSize: 'var(--font-size-sm)',
                fontWeight: isSelected ? 600 : 400,
                color: isSelected ? 'var(--text-primary)' : 'var(--text-secondary)',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                whiteSpace: 'nowrap',
              }}
            >
              {name}
            </div>
            <div
              style={{
                fontSize: 'var(--font-size-xs)',
                color: 'var(--text-muted)',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                whiteSpace: 'nowrap',
              }}
            >
              {subtitle}
            </div>
          </div>
          {onDelete && (
            <span
              className="project-delete-btn"
              onClick={handleDeleteClick}
              title="Delete knowledge base"
            >
              <Trash2 size={13} />
            </span>
          )}
          <ChevronRight
            size={12}
            style={{
              color: 'var(--text-muted)',
              flexShrink: 0,
              transform: isExpanded ? 'rotate(90deg)' : 'rotate(0deg)',
              transition: 'transform var(--transition-fast)',
            }}
          />
        </button>
        {isExpanded && children}
      </div>

      <ConfirmModal
        isOpen={showDeleteModal}
        onClose={() => setShowDeleteModal(false)}
        onConfirm={handleConfirmDelete}
        title="Delete Knowledge Base"
        message={`Are you sure you want to delete "${name}"? This will delete all the records and chats associated with this knowledge base. This action cannot be undone.`}
        confirmText="Delete"
        variant="danger"
      />
    </>
  );
};

const itemStyle: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: '10px',
  padding: '10px 12px',
  width: '100%',
  border: 'none',
  borderRadius: 'var(--radius-md)',
  cursor: 'pointer',
  textAlign: 'left',
  transition: 'all var(--transition-fast)',
};

