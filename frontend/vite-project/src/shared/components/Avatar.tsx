import React from 'react';

interface AvatarProps {
  type: 'user' | 'bot';
  size?: number;
}

export const Avatar: React.FC<AvatarProps> = ({ type, size = 32 }) => {
  if (type === 'user') {
    return (
      <div
        style={{
          width: size,
          height: size,
          borderRadius: '50%',
          background: 'var(--accent-gradient)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          fontSize: size * 0.4,
          fontWeight: 600,
          color: 'var(--text-on-accent)',
          flexShrink: 0,
        }}
      >
        JD
      </div>
    );
  }

  return (
    <div
      style={{
        width: size,
        height: size,
        borderRadius: '50%',
        background: 'var(--accent-green)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        fontSize: size * 0.45,
        flexShrink: 0,
      }}
    >
      🤖
    </div>
  );
};
