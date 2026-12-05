import { AlertTriangle, Info } from 'lucide-react';
import type { Disclaimer } from '../api/types';

interface DisclaimerBannerProps {
  disclaimer: Disclaimer;
}

export function DisclaimerBanner({ disclaimer }: DisclaimerBannerProps) {
  const isWarning = disclaimer.severity === 'warning';
  return (
    <div className={`flex items-start gap-3 rounded-lg border p-4 text-sm ${
      isWarning
        ? 'border-amber-200 bg-amber-50 text-amber-800'
        : 'border-blue-200 bg-blue-50 text-blue-800'
    }`}>
      {isWarning ? (
        <AlertTriangle className="h-5 w-5 shrink-0 text-amber-500" />
      ) : (
        <Info className="h-5 w-5 shrink-0 text-blue-500" />
      )}
      <p>{disclaimer.text}</p>
    </div>
  );
}
