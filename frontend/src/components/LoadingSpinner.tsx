import { Loader2 } from 'lucide-react';

const SIZE_MAP: Record<string, string> = {
  sm: 'h-4 w-4',
  md: 'h-6 w-6',
  lg: 'h-10 w-10',
};

export function LoadingSpinner({ className = '', size = 'md' }: { className?: string; size?: string }) {
  const sizeClass = SIZE_MAP[size] || SIZE_MAP.md;
  return <Loader2 className={`${sizeClass} animate-spin text-slate-400 ${className}`} />;
}
