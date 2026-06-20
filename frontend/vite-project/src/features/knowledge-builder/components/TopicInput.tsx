import React from 'react';
import { Search } from 'lucide-react';

interface TopicInputProps {
  topic: string;
  onTopicChange: (value: string) => void;
  onFetch: () => void;
}

export const TopicInput: React.FC<TopicInputProps> = ({ topic, onTopicChange, onFetch }) => {
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && topic.trim()) onFetch();
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-md)' }}>
      <label style={{ fontSize: 'var(--font-size-md)', fontWeight: 600, color: 'var(--text-primary)' }}>
        Enter Topic
      </label>
      <input
        type="text"
        value={topic}
        onChange={(e) => onTopicChange(e.target.value)}
        onKeyDown={handleKeyDown}
        placeholder="e.g. Machine Learning, Blockchain, Cybersecurity..."
        className="kb-topic-input"
      />
      <button
        className="kb-fetch-btn"
        onClick={onFetch}
        disabled={!topic.trim()}
      >
        <Search size={14} />
        Fetch Sub-topics &gt;
      </button>
    </div>
  );
};
