import React, { useState } from 'react';
import { Modal } from '../../../shared/components/Modal';
import { Button } from '../../../shared/components/Button';

interface AttachLinkModalProps {
  isOpen: boolean;
  onClose: () => void;
  onAttach: (url: string) => void;
}

export const AttachLinkModal: React.FC<AttachLinkModalProps> = ({ isOpen, onClose, onAttach }) => {
  const [url, setUrl] = useState('');

  const handleAttach = () => {
    if (url.trim()) {
      onAttach(url.trim());
      setUrl('');
      onClose();
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') handleAttach();
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="Attach Link">
      <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
        <input
          type="url"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="https://example.com"
          autoFocus
          style={inputStyle}
        />
        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '12px' }}>
          <Button variant="ghost" onClick={onClose} style={{ color: 'var(--text-secondary)' }}>
            Cancel
          </Button>
          <Button variant="primary" onClick={handleAttach}>
            Attach
          </Button>
        </div>
      </div>
    </Modal>
  );
};

const inputStyle: React.CSSProperties = {
  width: '100%',
  padding: '12px 16px',
  background: 'var(--bg-surface)',
  border: '1px solid var(--border-light)',
  borderRadius: 'var(--radius-md)',
  color: 'var(--text-primary)',
  fontSize: 'var(--font-size-md)',
  outline: 'none',
  transition: 'border-color var(--transition-fast)',
};
