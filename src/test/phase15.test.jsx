import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { ToastProvider } from '@/context/ToastContext';
import GmailInboxPage from '@/pages/app/inbox/GmailInboxPage';
import GmailThreadPage from '@/pages/app/inbox/GmailThreadPage';
import GmailDraftsPage from '@/pages/app/inbox/GmailDraftsPage';
import GmailSyncPage from '@/pages/app/inbox/GmailSyncPage';
import GmailMessageViewer from '@/components/gmail/GmailMessageViewer';
import { gmailService } from '@/services/gmailService';
import { googleIntegrationService } from '@/services/googleIntegrationService';

vi.mock('@/services/gmailService', () => ({
  gmailService: {
    getSyncStatus: vi.fn(),
    getSyncHistory: vi.fn(),
    getLabels: vi.fn(),
    getInbox: vi.fn(),
    getLabelMessages: vi.fn(),
    getMessage: vi.fn(),
    getThread: vi.fn(),
    getDrafts: vi.fn(),
    getDraft: vi.fn(),
    startSync: vi.fn(),
    refreshSync: vi.fn(),
    pauseSync: vi.fn(),
    resumeSync: vi.fn(),
  },
}));

vi.mock('@/services/googleIntegrationService', () => ({
  googleIntegrationService: {
    initiateConnect: vi.fn(),
  },
}));

const SYNCED_STATUS = {
  gmail_sync_enabled: true,
  google_connected: true,
  gmail_authorized: true,
  requires_reauthorization: false,
  ui_state: 'completed',
  sync_status: 'completed',
  google_email: 'alice@example.com',
  gmail_email_address: 'alice@example.com',
  initial_sync_completed: true,
  automatic_sync_enabled: true,
  is_syncing: false,
  progress_percent: null,
  sync_config: {
    scope_preset: 'inbox_only',
    selected_label_ids: [],
    recent_days: 30,
    max_messages: 100,
    include_drafts: true,
    include_spam_trash: false,
  },
  counts: {
    messages: 2,
    threads: 1,
    labels: 3,
    drafts: 1,
  },
  last_sync_completed_at: '2026-11-10T14:30:00Z',
  last_incremental_sync_at: '2026-11-10T14:35:00Z',
  last_error_code: null,
  last_error_message: null,
  read_only_mode: true,
};

const SAMPLE_LABELS = [
  { gmail_label_id: 'INBOX', name: 'Inbox', label_type: 'system', folder_group: 'primary', messages_unread: 1 },
  { gmail_label_id: 'STARRED', name: 'Starred', label_type: 'system', folder_group: 'primary', messages_unread: 1 },
  { gmail_label_id: 'Label_Work', name: 'Work', label_type: 'user', folder_group: 'user', messages_unread: 2 },
];

const SAMPLE_MESSAGES = [
  {
    id: 'uuid-msg-1',
    gmail_message_id: 'm1',
    gmail_thread_id: 't1',
    thread_uuid: 'uuid-thread-1',
    thread_message_count: 2,
    subject: 'Quarterly Roadmap Review',
    sender_name: 'Elena Vance',
    sender_email: 'elena@acme.test',
    recipient_metadata: [{ name: 'Alice', email: 'alice@example.com' }],
    snippet: 'Please review the attached Q4 milestones.',
    received_at: '2026-11-10T14:30:00Z',
    is_unread: true,
    is_starred: true,
    is_important: true,
    has_attachments: true,
    attachment_count: 1,
  },
  {
    id: 'uuid-msg-2',
    gmail_message_id: 'm2',
    gmail_thread_id: 't2',
    thread_uuid: 'uuid-thread-2',
    thread_message_count: 1,
    subject: 'Welcome to MailGenius',
    sender_name: 'Team Updates',
    sender_email: 'updates@acme.test',
    recipient_metadata: [{ name: 'Alice', email: 'alice@example.com' }],
    snippet: 'Here is your weekly digest.',
    received_at: '2026-11-09T10:00:00Z',
    is_unread: false,
    is_starred: false,
    is_important: false,
    has_attachments: false,
    attachment_count: 0,
  },
];

const SAMPLE_MESSAGE_DETAIL = {
  ...SAMPLE_MESSAGES[0],
  cc_metadata: [{ name: 'Ops', email: 'ops@acme.test' }],
  labels: [{ gmail_label_id: 'INBOX', name: 'Inbox' }],
  attachment_metadata: [
    { filename: 'Q4-Roadmap.pdf', mime_type: 'application/pdf', size_bytes: 204800, is_inline: false },
  ],
  blocked_remote_images_count: 2,
  has_html_body: true,
  has_plain_body: true,
  body_text: 'Plain text Q4 milestones summary.',
  body_html:
    '<p>Formatted <strong>Q4 milestones</strong>.</p><script>window.__xss=true</script><img src="https://track.test/open.gif" /><a href="https://acme.test/plan">Open Plan</a>',
  is_read_only: true,
};

function renderWithRouter(ui, { initialEntries = ['/app/inbox'], path = '/app/inbox' } = {}) {
  return render(
    <ToastProvider>
      <MemoryRouter initialEntries={initialEntries}>
        <Routes>
          <Route path={path} element={ui} />
          <Route path="/app/inbox/labels/:labelId" element={ui} />
          <Route path="/app/inbox/threads/:threadId" element={ui} />
          <Route path="/app/inbox/drafts" element={ui} />
          <Route path="/app/inbox/sync" element={ui} />
          <Route path="/app/inbox" element={ui} />
        </Routes>
      </MemoryRouter>
    </ToastProvider>,
  );
}

describe('Phase 15 — Read-Only Gmail Inbox, Threads, Drafts & Synchronization UI', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    gmailService.getLabels.mockResolvedValue(SAMPLE_LABELS);
    gmailService.getInbox.mockResolvedValue({
      items: SAMPLE_MESSAGES,
      pagination: {
        page: 1,
        page_size: 20,
        total_items: 2,
        total_pages: 2,
        has_next: true,
        has_previous: false,
      },
    });
    gmailService.getLabelMessages.mockResolvedValue({
      label: { gmail_label_id: 'Label_Work', name: 'Work' },
      items: [SAMPLE_MESSAGES[0]],
      pagination: {
        page: 1,
        page_size: 20,
        total_items: 1,
        total_pages: 1,
        has_next: false,
        has_previous: false,
      },
    });
    gmailService.getMessage.mockResolvedValue(SAMPLE_MESSAGE_DETAIL);
    gmailService.getSyncHistory.mockResolvedValue([
      {
        id: 'run-1',
        run_type: 'initial',
        status: 'completed',
        messages_upserted: 2,
        drafts_synced: 1,
        failed_items_count: 0,
        started_at: '2026-11-10T14:29:00Z',
      },
    ]);
  });

  it('shows incremental read-only permission gate when Google is connected without gmail.readonly', async () => {
    gmailService.getSyncStatus.mockResolvedValue({
      ...SYNCED_STATUS,
      gmail_authorized: false,
      ui_state: 'permission_required',
      initial_sync_completed: false,
    });
    googleIntegrationService.initiateConnect.mockResolvedValue({
      authorization_url: null,
    });

    renderWithRouter(<GmailInboxPage />);

    expect(
      await screen.findByRole('heading', { name: /Authorize Read-Only Gmail Access/i }),
    ).toBeInTheDocument();
    expect(screen.getByText(/https:\/\/www\.googleapis\.com\/auth\/gmail\.readonly/i)).toBeInTheDocument();
    expect(screen.getByText(/Strictly read-only:/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Authorize Read-Only Gmail Access/i }));
    await waitFor(() => {
      expect(googleIntegrationService.initiateConnect).toHaveBeenCalledWith({
        mode: 'authorize_gmail',
        returnTarget: 'inbox',
      });
    });
  });

  it('shows reauthorization warning when Gmail permission expired or was revoked', async () => {
    gmailService.getSyncStatus.mockResolvedValue({
      ...SYNCED_STATUS,
      requires_reauthorization: true,
      ui_state: 'reauthorization_required',
      last_error_message: 'Your Google Gmail permission was revoked.',
    });

    renderWithRouter(<GmailInboxPage />);
    expect(await screen.findByText(/Gmail Reauthorization Required/i)).toBeInTheDocument();
    expect(screen.getByText(/Your Google Gmail permission was revoked\./i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Reauthorize Gmail Access/i })).toBeInTheDocument();
  });

  it('shows selective initial sync onboarding when authorized but not synchronized yet', async () => {
    gmailService.getSyncStatus.mockResolvedValue({
      ...SYNCED_STATUS,
      ui_state: 'not_synchronized',
      initial_sync_completed: false,
    });
    gmailService.startSync.mockResolvedValue({ status: SYNCED_STATUS });

    renderWithRouter(<GmailInboxPage />);
    expect(await screen.findByText(/Start Read-Only Gmail Synchronization/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Start Gmail Synchronization/i }));
    await waitFor(() => {
      expect(gmailService.startSync).toHaveBeenCalledWith(
        expect.objectContaining({
          scope_preset: 'inbox_only',
          recent_days: 30,
          max_messages: 100,
          include_drafts: true,
          include_spam_trash: false,
        }),
      );
    });
  });

  it('renders synced Gmail inbox, selects message, shows sanitized content and pagination', async () => {
    gmailService.getSyncStatus.mockResolvedValue(SYNCED_STATUS);

    renderWithRouter(<GmailInboxPage />);

    expect(await screen.findByText('Quarterly Roadmap Review')).toBeInTheDocument();
    expect(screen.getByText('Welcome to MailGenius')).toBeInTheDocument();
    expect(screen.getByText('Work')).toBeInTheDocument();
    expect(screen.getByText(/Read-Only Gmail/i)).toBeInTheDocument();

    // Select a message to open in the reading pane
    fireEvent.click(screen.getByText('Quarterly Roadmap Review'));
    await waitFor(() => {
      expect(gmailService.getMessage).toHaveBeenCalledWith(
        'uuid-msg-1',
        expect.objectContaining({ includeBody: true }),
      );
    });

    expect(await screen.findByText(/2 remote images were blocked/i)).toBeInTheDocument();
    expect(screen.getByText('Q4-Roadmap.pdf')).toBeInTheDocument();

    // Ensure no write/send buttons exist in read-only inbox viewer
    expect(screen.queryByRole('button', { name: /^Reply$/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /^Send$/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /^Delete$/i })).not.toBeInTheDocument();

    // Pagination triggers page 2 query
    fireEvent.click(screen.getByRole('button', { name: /Next/i }));
    await waitFor(() => {
      expect(gmailService.getInbox).toHaveBeenCalledWith(
        expect.objectContaining({ page: 2 }),
        expect.any(Object),
      );
    });
  });

  it('handles inbox empty state, error retry, debounced search, and filter updates', async () => {
    gmailService.getSyncStatus.mockResolvedValue(SYNCED_STATUS);
    gmailService.getInbox.mockRejectedValueOnce({ message: 'Temporary database error' });

    renderWithRouter(<GmailInboxPage />);

    expect(await screen.findByText(/Unable to load messages/i)).toBeInTheDocument();
    expect(screen.getByText(/Temporary database error/i)).toBeInTheDocument();

    gmailService.getInbox.mockResolvedValueOnce({
      items: [],
      pagination: { page: 1, page_size: 20, total_items: 0, total_pages: 1, has_next: false, has_previous: false },
    });
    fireEvent.click(screen.getByRole('button', { name: /Try again/i }));
    expect(await screen.findByText(/No synchronized messages in this view/i)).toBeInTheDocument();

    // Type search query -> debounced call to getInbox
    const searchInput = screen.getByLabelText(/Search synchronized Gmail messages/i);
    fireEvent.change(searchInput, { target: { value: 'from:elena' } });
    await waitFor(
      () => {
        expect(gmailService.getInbox).toHaveBeenCalledWith(
          expect.objectContaining({ q: 'from:elena' }),
          expect.any(Object),
        );
      },
      { timeout: 1500 },
    );
  });

  it('sanitizes untrusted HTML strictly and switches to Plain Text mode in GmailMessageViewer', () => {
    render(
      <MemoryRouter>
        <GmailMessageViewer message={SAMPLE_MESSAGE_DETAIL} />
      </MemoryRouter>,
    );

    const htmlContainer = screen.getByTestId('gmail-sanitized-html-body');
    expect(htmlContainer.innerHTML).not.toContain('<script');
    expect(htmlContainer.innerHTML).not.toContain('<img');
    expect(htmlContainer.innerHTML).toContain('Q4 milestones');
    expect(screen.getByText(/2 remote images were blocked/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Plain Text/i }));
    expect(screen.getByTestId('gmail-plain-text-body')).toHaveTextContent(
      'Plain text Q4 milestones summary.',
    );
  });

  it('renders chronological conversation thread with expand/collapse controls', async () => {
    gmailService.getSyncStatus.mockResolvedValue(SYNCED_STATUS);
    gmailService.getThread.mockResolvedValue({
      id: 'uuid-thread-1',
      gmail_thread_id: 't1',
      subject: 'Quarterly Roadmap Review',
      message_count: 2,
      participants: [
        { name: 'Elena Vance', email: 'elena@acme.test' },
        { name: 'Alice', email: 'alice@example.com' },
      ],
      messages: [
        {
          ...SAMPLE_MESSAGE_DETAIL,
          id: 'm1',
          sender_name: 'Elena Vance',
          body_text: 'Earlier message content.',
          body_html: '<p>Earlier message content.</p>',
        },
        {
          ...SAMPLE_MESSAGE_DETAIL,
          id: 'm2',
          sender_name: 'Alice',
          body_text: 'Latest message content.',
          body_html: '<p>Latest message content.</p>',
        },
      ],
      messages_pagination: { page: 1, page_size: 25, total_items: 2, total_pages: 1, has_next: false, has_previous: false },
    });

    renderWithRouter(<GmailThreadPage />, {
      initialEntries: ['/app/inbox/threads/uuid-thread-1'],
      path: '/app/inbox/threads/:threadId',
    });

    expect(await screen.findByText('Quarterly Roadmap Review')).toBeInTheDocument();
    expect(screen.getByText(/Read-Only Conversation/i)).toBeInTheDocument();
    // Latest message expanded by default
    expect(await screen.findByText('Latest message content.')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Expand All/i }));
    expect(await screen.findByText('Earlier message content.')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Collapse All/i }));
    expect(screen.queryByText('Latest message content.')).not.toBeInTheDocument();
  });

  it('renders read-only Gmail drafts clearly separated from internal editable MailGenius drafts', async () => {
    gmailService.getSyncStatus.mockResolvedValue(SYNCED_STATUS);
    gmailService.getDrafts.mockResolvedValue({
      items: [
        {
          id: 'draft-uuid-1',
          source: 'gmail',
          gmail_draft_id: 'gd_1',
          subject: 'Partnership Proposal Draft',
          recipient_metadata: [{ name: 'Partner', email: 'partner@example.com' }],
          snippet: 'Drafted in Gmail web UI...',
          sync_status: 'synced',
          is_read_only: true,
          provider_updated_at: '2026-11-10T12:00:00Z',
        },
      ],
      pagination: { page: 1, page_size: 20, total_items: 1, total_pages: 1, has_next: false, has_previous: false },
    });
    gmailService.getDraft.mockResolvedValue({
      id: 'draft-uuid-1',
      source: 'gmail',
      gmail_draft_id: 'gd_1',
      subject: 'Partnership Proposal Draft',
      recipient_metadata: [{ name: 'Partner', email: 'partner@example.com' }],
      body_text: 'Full read-only draft text.',
      body_html: '<p>Full read-only draft text.</p>',
      is_read_only: true,
    });

    renderWithRouter(<GmailDraftsPage />, {
      initialEntries: ['/app/inbox/drafts'],
      path: '/app/inbox/drafts',
    });

    expect(await screen.findByText('Partnership Proposal Draft')).toBeInTheDocument();
    expect(screen.getByText(/Gmail Draft \(Read-Only\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Open Editable MailGenius AI Drafts/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText('Partnership Proposal Draft'));
    expect(await screen.findByText('Full read-only draft text.')).toBeInTheDocument();
  });

  it('renders Gmail Sync Settings with pause, resume, refresh, and run history', async () => {
    gmailService.getSyncStatus.mockResolvedValue(SYNCED_STATUS);
    gmailService.pauseSync.mockResolvedValue({
      status: { ...SYNCED_STATUS, ui_state: 'paused', automatic_sync_enabled: false },
    });
    gmailService.resumeSync.mockResolvedValue({
      status: { ...SYNCED_STATUS, ui_state: 'completed', automatic_sync_enabled: true },
    });

    renderWithRouter(<GmailSyncPage />, {
      initialEntries: ['/app/inbox/sync'],
      path: '/app/inbox/sync',
    });

    expect(await screen.findByText(/Gmail Synchronization Status/i)).toBeInTheDocument();
    expect(screen.getByText(/Synchronization History/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Pause Automatic Sync/i }));
    await waitFor(() => {
      expect(gmailService.pauseSync).toHaveBeenCalled();
    });
    expect(await screen.findByRole('button', { name: /Resume Automatic Sync/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Resume Automatic Sync/i }));
    await waitFor(() => {
      expect(gmailService.resumeSync).toHaveBeenCalled();
    });
  });
});
