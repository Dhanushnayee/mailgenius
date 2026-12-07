import { NavLink } from 'react-router-dom';
import {
  AlertOctagon,
  FileText,
  Inbox,
  Mail,
  Send,
  Star,
  Tag,
  Trash2,
  Bookmark,
} from 'lucide-react';
import { GMAIL_CATEGORY_LABELS, GMAIL_SYSTEM_FOLDERS } from '@/constants/gmailInbox';
import { cn } from '@/utils/cn';

const SYSTEM_ICONS = {
  INBOX: Inbox,
  STARRED: Star,
  IMPORTANT: Bookmark,
  SENT: Send,
  DRAFT: FileText,
  ALL_MAIL: Mail,
  SPAM: AlertOctagon,
  TRASH: Trash2,
};

function NavItem({ to, label, icon: Icon, count = 0, active = false, color = '', onSelect }) {
  return (
    <NavLink
      to={to}
      end={to === '/app/inbox'}
      onClick={onSelect}
      className={({ isActive }) =>
        cn(
          'flex items-center justify-between gap-2 rounded-[var(--radius-md)] px-2.5 py-1.5 text-[13px] transition-colors',
          isActive || active
            ? 'bg-[var(--color-primary-soft)] font-semibold text-[var(--color-primary-soft-text)]'
            : 'text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-subtle)] hover:text-[var(--color-text-primary)]',
        )
      }
    >
      <span className="flex min-w-0 items-center gap-2">
        {color ? (
          <span
            className="h-2.5 w-2.5 shrink-0 rounded-full border border-black/10"
            style={{ backgroundColor: color }}
            aria-hidden="true"
          />
        ) : Icon ? (
          <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
        ) : (
          <Tag className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        )}
        <span className="truncate">{label}</span>
      </span>
      {count > 0 && (
        <span className="font-code shrink-0 text-[11px] font-medium text-[var(--color-text-muted)] tabular-nums">
          {count}
        </span>
      )}
    </NavLink>
  );
}

/**
 * Displays synchronized Gmail system folders, categories, and user-created labels with unread counts.
 */
export default function GmailLabelList({
  labelsById = {},
  userLabels = [],
  draftsCount = 0,
  activeLabelId = null,
  onSelectLabel = null,
}) {
  const primaryFolders = GMAIL_SYSTEM_FOLDERS.filter((f) => f.group === 'primary');
  const secondaryFolders = GMAIL_SYSTEM_FOLDERS.filter((f) => f.group === 'secondary');

  return (
    <nav aria-label="Gmail folders and labels" className="space-y-4">
      <div className="space-y-0.5">
        <p className="px-2.5 pb-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
          Mailbox
        </p>
        {primaryFolders.map((folder) => {
          const synced = labelsById[folder.id];
          const count =
            folder.id === 'DRAFT'
              ? draftsCount || synced?.messages_total || 0
              : synced?.messages_unread || 0;
          return (
            <NavItem
              key={folder.id}
              to={folder.route}
              label={folder.label}
              icon={SYSTEM_ICONS[folder.id]}
              count={count}
              active={activeLabelId === folder.id}
              onSelect={onSelectLabel}
            />
          );
        })}
      </div>

      <div className="space-y-0.5">
        <p className="px-2.5 pb-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
          Categories
        </p>
        {GMAIL_CATEGORY_LABELS.map((cat) => {
          const synced = labelsById[cat.id];
          return (
            <NavItem
              key={cat.id}
              to={`/app/inbox/labels/${encodeURIComponent(cat.id)}`}
              label={cat.label}
              count={synced?.messages_unread || 0}
              active={activeLabelId === cat.id}
              onSelect={onSelectLabel}
            />
          );
        })}
      </div>

      <div className="space-y-0.5">
        <p className="px-2.5 pb-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
          More Folders
        </p>
        {secondaryFolders.map((folder) => {
          const synced = labelsById[folder.id];
          return (
            <NavItem
              key={folder.id}
              to={folder.route}
              label={folder.label}
              icon={SYSTEM_ICONS[folder.id]}
              count={synced?.messages_unread || 0}
              active={activeLabelId === folder.id}
              onSelect={onSelectLabel}
            />
          );
        })}
      </div>

      <div className="space-y-0.5">
        <p className="px-2.5 pb-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
          Labels
        </p>
        {userLabels.length === 0 ? (
          <p className="px-2.5 py-1 text-xs text-[var(--color-text-muted)]">
            No custom labels synced
          </p>
        ) : (
          userLabels.map((lbl) => (
            <NavItem
              key={lbl.gmail_label_id}
              to={`/app/inbox/labels/${encodeURIComponent(lbl.gmail_label_id)}`}
              label={lbl.name}
              count={lbl.messages_unread || 0}
              color={lbl.color_background}
              active={activeLabelId === lbl.gmail_label_id}
              onSelect={onSelectLabel}
            />
          ))
        )}
      </div>
    </nav>
  );
}
