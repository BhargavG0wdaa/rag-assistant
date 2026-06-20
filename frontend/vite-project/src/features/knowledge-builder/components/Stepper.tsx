import React from 'react';
import { Check } from 'lucide-react';

interface StepperProps {
  activeStep: number;
}

const steps = [
  { id: 1, label: 'Topic' },
  { id: 2, label: 'Sub-topics' },
  { id: 3, label: 'Domains' },
  { id: 4, label: 'Links' },
];

export const Stepper: React.FC<StepperProps> = ({ activeStep }) => {
  return (
    <div style={containerStyle}>
      {steps.map((step, index) => {
        const isCompleted = step.id < activeStep;
        const isActive = step.id === activeStep;
        const isPending = step.id > activeStep;

        return (
          <React.Fragment key={step.id}>
            <div style={stepStyle}>
              <div
                style={{
                  ...circleStyle,
                  background: isCompleted
                    ? 'var(--accent-green)'
                    : isActive
                    ? 'var(--accent-blue-solid)'
                    : 'var(--bg-surface)',
                  color: isCompleted || isActive ? 'var(--text-on-accent)' : 'var(--text-muted)',
                  border: isPending ? '1px solid var(--border-light)' : 'none',
                }}
              >
                {isCompleted ? <Check size={14} strokeWidth={3} /> : step.id}
              </div>
              <span
                style={{
                  fontSize: 'var(--font-size-xs)',
                  color: isCompleted
                    ? 'var(--accent-green)'
                    : isActive
                    ? 'var(--text-primary)'
                    : 'var(--text-muted)',
                  fontWeight: isActive ? 600 : 400,
                }}
              >
                {step.label}
              </span>
            </div>
            {index < steps.length - 1 && (
              <div
                style={{
                  flex: 1,
                  height: '2px',
                  background: isCompleted ? 'var(--accent-green)' : 'var(--border-color)',
                  marginTop: '16px',
                  borderRadius: '1px',
                }}
              />
            )}
          </React.Fragment>
        );
      })}
    </div>
  );
};

const containerStyle: React.CSSProperties = {
  display: 'flex',
  alignItems: 'flex-start',
  gap: '4px',
  padding: '0 4px',
};

const stepStyle: React.CSSProperties = {
  display: 'flex',
  flexDirection: 'column',
  alignItems: 'center',
  gap: '4px',
  minWidth: '44px',
};

const circleStyle: React.CSSProperties = {
  width: '26px',
  height: '26px',
  borderRadius: '50%',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  fontSize: 'var(--font-size-sm)',
  fontWeight: 700,
  transition: 'all var(--transition-fast)',
};
