import React, { useCallback, useRef } from 'react';

interface ResizeHandleProps {
  onResize: (delta: number) => void;
  direction?: 'left' | 'right';
}

export const ResizeHandle: React.FC<ResizeHandleProps> = ({ onResize, direction = 'right' }) => {
  const isDragging = useRef(false);
  const lastX = useRef(0);

  const handleMouseDown = useCallback(
    (e: React.MouseEvent) => {
      e.preventDefault();
      isDragging.current = true;
      lastX.current = e.clientX;
      document.body.style.cursor = 'col-resize';
      document.body.style.userSelect = 'none';

      const handleMouseMove = (moveEvent: MouseEvent) => {
        if (!isDragging.current) return;
        const delta = moveEvent.clientX - lastX.current;
        lastX.current = moveEvent.clientX;
        onResize(direction === 'right' ? delta : -delta);
      };

      const handleMouseUp = () => {
        isDragging.current = false;
        document.body.style.cursor = '';
        document.body.style.userSelect = '';
        document.removeEventListener('mousemove', handleMouseMove);
        document.removeEventListener('mouseup', handleMouseUp);
      };

      document.addEventListener('mousemove', handleMouseMove);
      document.addEventListener('mouseup', handleMouseUp);
    },
    [onResize, direction]
  );

  return (
    <div
      onMouseDown={handleMouseDown}
      style={{
        width: '5px',
        cursor: 'col-resize',
        background: 'transparent',
        position: 'relative',
        flexShrink: 0,
        zIndex: 10,
      }}
    >
      {/* Visible line on hover */}
      <div
        style={{
          position: 'absolute',
          top: 0,
          bottom: 0,
          left: '2px',
          width: '1px',
          background: 'var(--border-color)',
          transition: 'background var(--transition-fast)',
        }}
      />
    </div>
  );
};
