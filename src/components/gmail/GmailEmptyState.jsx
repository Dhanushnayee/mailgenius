import { Inbox } from 'lucide-react';
import { EmptyState } from '@/components/ui';

/**
 * Honest empty state for synchronized Gmail views (inbox, labels, search, drafts, threads).
 */
export default function GmailEmptyState({
  icon = Inbox,
  title = 'No synchronized messages',
  description = 'No synchronized Gmail messages match the current view.',
  action = null,
  secondaryAction = null,
  compact = false,
  className = '',
}) {
  return (
    <EmptyState
      icon={icon}
      title={title}
      description={description}
      action={action}
      secondaryAction={secondaryAction}
      compact={compact}
      className={className}
    />
  );
}
