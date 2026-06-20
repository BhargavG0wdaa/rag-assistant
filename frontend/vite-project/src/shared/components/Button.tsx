import React from 'react';

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'ghost' | 'icon' | 'accent';
  size?: 'sm' | 'md' | 'lg';
  fullWidth?: boolean;
  children: React.ReactNode;
}

export const Button: React.FC<ButtonProps> = ({
  variant = 'primary',
  size = 'md',
  fullWidth = false,
  children,
  className = '',
  style,
  ...props
}) => {
  const baseStyle: React.CSSProperties = {
    display: 'inline-flex',
    alignItems: 'center',
    justifyContent: 'center',
    gap: '8px',
    borderRadius: variant === 'icon' ? '50%' : 'var(--radius-md)',
    fontWeight: 500,
    cursor: 'pointer',
    transition: 'all var(--transition-fast)',
    border: 'none',
    width: fullWidth ? '100%' : undefined,
    ...style,
  };

  const sizeStyles: Record<string, React.CSSProperties> = {
    sm: { padding: '6px 12px', fontSize: 'var(--font-size-sm)' },
    md: { padding: '10px 16px', fontSize: 'var(--font-size-md)' },
    lg: { padding: '12px 20px', fontSize: 'var(--font-size-lg)' },
  };

  const variantStyles: Record<string, React.CSSProperties> = {
    primary: {
      background: 'var(--accent-blue-solid)',
      color: 'var(--text-on-accent)',
    },
    accent: {
      background: 'var(--accent-purple-gradient)',
      color: 'var(--text-on-accent)',
    },
    ghost: {
      background: 'transparent',
      color: 'var(--text-secondary)',
    },
    icon: {
      background: 'transparent',
      color: 'var(--text-muted)',
      padding: '8px',
      minWidth: 'unset',
    },
  };

  const computedStyle: React.CSSProperties = {
    ...baseStyle,
    ...(variant !== 'icon' ? sizeStyles[size] : {}),
    ...variantStyles[variant],
    ...style,
  };

  return (
    <button className={`btn btn-${variant} ${className}`} style={computedStyle} {...props}>
      {children}
    </button>
  );
};
