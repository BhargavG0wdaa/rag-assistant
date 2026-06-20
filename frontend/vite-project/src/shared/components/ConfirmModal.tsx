import React from 'react';
import { AlertTriangle } from 'lucide-react';

interface ConfirmModalProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: () => void;
  title: string;
  message: string;
  confirmText?: string;
  cancelText?: string;
  variant?: 'danger' | 'warning';
}

export const ConfirmModal: React.FC<ConfirmModalProps> = ({
  isOpen,
  onClose,
  onConfirm,
  title,
  message,
  confirmText = 'Delete',
  cancelText = 'Cancel',
  variant = 'danger',
}) => {
  if (!isOpen) return null;

  const handleConfirm = () => {
    onConfirm();
    onClose();
  };

  return (
    <div style={overlayStyle} onClick={onClose}>
      <div style={modalStyle} onClick={(e) => e.stopPropagation()}>
        <div style={iconContainerStyle}>
          <AlertTriangle
            size={32}
            style={{ color: variant === 'danger' ? '#ef4444' : '#f59e0b' }}
          />
        </div>
        <h3 style={titleStyle}>{title}</h3>
        <p style={messageStyle}>{message}</p>
        <div style={buttonContainerStyle}>
          <button style={cancelBtnStyle} onClick={onClose}>
            {cancelText}
          </button>
          <button
            style={{
              ...confirmBtnStyle,
              background: variant === 'danger' ? '#ef4444' : '#f59e0b',
            }}
            onClick={handleConfirm}
          >
            {confirmText}
          </button>
        </div>
      </div>
    </div>
  );
};

const overlayStyle: React.CSSProperties = {
  position: 'fixed',
  inset: 0,
  background: 'rgba(0, 0, 0, 0.6)',
  backdropFilter: 'blur(4px)',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  zIndex: 1000,
  animation: 'fadeIn 0.15s ease',
};

const modalStyle: React.CSSProperties = {
  background: 'var(--bg-tertiary)',
  borderRadius: 'var(--radius-lg)',
  border: '1px solid var(--border-light)',
  width: '100%',
  maxWidth: 400,
  padding: '24px',
  boxShadow: 'var(--shadow-modal)',
  animation: 'scaleIn 0.15s ease',
  textAlign: 'center',
};

const iconContainerStyle: React.CSSProperties = {
  display: 'flex',
  justifyContent: 'center',
  marginBottom: '16px',
};

const titleStyle: React.CSSProperties = {
  fontSize: 'var(--font-size-lg)',
  fontWeight: 600,
  color: 'var(--text-primary)',
  marginBottom: '8px',
};

const messageStyle: React.CSSProperties = {
  fontSize: 'var(--font-size-sm)',
  color: 'var(--text-secondary)',
  marginBottom: '24px',
  lineHeight: 1.5,
};

const buttonContainerStyle: React.CSSProperties = {
  display: 'flex',
  gap: '12px',
  justifyContent: 'center',
};

const cancelBtnStyle: React.CSSProperties = {
  padding: '10px 20px',
  fontSize: 'var(--font-size-sm)',
  fontWeight: 500,
  background: 'var(--bg-surface-hover)',
  color: 'var(--text-secondary)',
  border: 'none',
  borderRadius: 'var(--radius-md)',
  cursor: 'pointer',
  transition: 'all 0.15s ease',
};

const confirmBtnStyle: React.CSSProperties = {
  padding: '10px 20px',
  fontSize: 'var(--font-size-sm)',
  fontWeight: 500,
  color: 'white',
  border: 'none',
  borderRadius: 'var(--radius-md)',
  cursor: 'pointer',
  transition: 'all 0.15s ease',
};
