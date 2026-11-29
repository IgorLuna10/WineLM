import type { SVGProps } from 'react';

export interface LogoMarkProps extends SVGProps<SVGSVGElement> {
  size?: number | string;
  variant?: 'burgundy' | 'white' | 'currentColor';
}

export function LogoMark({
  size = 32,
  variant = 'currentColor',
  className = '',
  ...props
}: LogoMarkProps) {
  const colorClass =
    variant === 'burgundy'
      ? 'text-wine'
      : variant === 'white'
        ? 'text-white'
        : '';

  return (
    <svg
      viewBox="0 0 48 48"
      fill="none"
      width={size}
      height={size}
      className={`shrink-0 ${colorClass} ${className}`.trim()}
      aria-hidden="true"
      {...props}
    >
      {/* Scan corner brackets */}
      <path
        d="M6 15V9a3 3 0 0 1 3-3h6"
        stroke="currentColor"
        strokeWidth="2.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M33 6h6a3 3 0 0 1 3 3v6"
        stroke="currentColor"
        strokeWidth="2.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M6 33v6a3 3 0 0 0 3 3h6"
        stroke="currentColor"
        strokeWidth="2.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M33 42h6a3 3 0 0 0 3-3v-6"
        stroke="currentColor"
        strokeWidth="2.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {/* Minimal wine glass silhouette */}
      <path
        d="M17 13c0 7.8 4.5 11.4 6 12.2v8.3h-3.5c-.8 0-1.5.7-1.5 1.5s.7 1.5 1.5 1.5h9c.8 0 1.5-.7 1.5-1.5s-.7-1.5-1.5-1.5H25v-8.3c1.5-.8 6-4.4 6-12.2H17z"
        fill="currentColor"
      />
    </svg>
  );
}

export interface WordmarkProps {
  className?: string;
  size?: number | string;
}

export function Wordmark({ className = 'text-xl', size }: WordmarkProps) {
  return (
    <span
      className={`font-serif font-semibold tracking-tight ${className}`}
      style={size ? { fontSize: typeof size === 'number' ? `${size}px` : size } : undefined}
    >
      WineLM
    </span>
  );
}

export interface LogoProps {
  markSize?: number | string;
  textSize?: string;
  variant?: 'burgundy' | 'white' | 'currentColor';
  className?: string;
  markClassName?: string;
  textClassName?: string;
}

export default function Logo({
  markSize = 28,
  textSize = 'text-lg',
  variant = 'currentColor',
  className = '',
  markClassName = '',
  textClassName = '',
}: LogoProps) {
  return (
    <div className={`inline-flex items-center gap-2 ${className}`}>
      <LogoMark size={markSize} variant={variant} className={markClassName} />
      <Wordmark className={`${textSize} ${textClassName}`.trim()} />
    </div>
  );
}
