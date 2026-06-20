import React from 'react';

const steps = [
  { num: 1, text: 'Enter a topic → AI finds sub-topics' },
  { num: 2, text: 'Select sub-topics → Get relevant domains' },
  { num: 3, text: 'Pick domains → Get web & PDF links' },
  { num: 4, text: 'Select sources → Build vector store' },
];

export const HowItWorks: React.FC = () => {
  return (
    <div style={containerStyle}>
      <h4 style={titleStyle}>HOW IT WORKS</h4>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
        {steps.map((step) => (
          <div key={step.num} style={stepRowStyle}>
            <div style={numStyle}>{step.num}</div>
            <span style={{ fontSize: 'var(--font-size-sm)', color: 'var(--text-secondary)' }}>
              {step.text}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
};

const containerStyle: React.CSSProperties = {
  background: 'var(--bg-surface)',
  borderRadius: 'var(--radius-lg)',
  padding: 'var(--space-xl)',
  border: '1px solid var(--border-color)',
};

const titleStyle: React.CSSProperties = {
  fontSize: 'var(--font-size-xs)',
  fontWeight: 700,
  color: 'var(--text-muted)',
  letterSpacing: '0.08em',
  marginBottom: 'var(--space-lg)',
};

const stepRowStyle: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: 'var(--space-md)',
};

const numStyle: React.CSSProperties = {
  width: '22px',
  height: '22px',
  borderRadius: '50%',
  background: 'var(--bg-tertiary)',
  border: '1px solid var(--border-light)',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  fontSize: 'var(--font-size-xs)',
  fontWeight: 600,
  color: 'var(--text-secondary)',
  flexShrink: 0,
};
