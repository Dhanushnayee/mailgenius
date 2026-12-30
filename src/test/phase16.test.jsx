import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { ToastProvider } from '@/context/ToastContext';
import ComposeEmail from '@/components/email/ComposeEmail';
import SentEmailsPage from '@/pages/app/email/SentEmailsPage';
import { gmailService } from '@/services/gmailService';
import { googleIntegrationService } from '@/services/googleIntegrationService';
import { emailService } from '@/services/emailService';
import { SEND_ACCEPTED_MESSAGE } from '@/constants/gmailSend';

vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    user: {
      id: 'user-1',
      email: 'alice@example.com',
      first_name: 'Alice',
      is_verified: true,
    },
  }),
}));

vi.mock('@/services/emailService', () => ({
  emailService: {
    createDraft: vi.fn(),
    updateDraft: vi.fn(),
    getDraft: vi.fn(),
    deleteDraft: vi.fn(),
    uploadAttachment: vi.fn(),
    deleteAttachment: vi.fn(),
    getAttachmentDownloadUrl: vi.fn((id) => `/api/v1/emails/attachments/${id}/download/`),
  },
}));

vi.mock('@/services/gmailService', () => ({
  gmailService: {
    getSendReadiness: vi.fn(),
    previewSend: vi.fn(),
    sendEmail: vi.fn(),
    getSendStatus: vi.fn(),
    reconcileSend: vi.fn(),
    uploadOutgoingAttachment: vi.fn(),
    getOutgoingAttachment: vi.fn(),
    deleteOutgoingAttachment: vi.fn(),
    listSentEmails: vi.fn(),
    searchSentEmails: vi.fn(),
    getSentEmailDetail: vi.fn(),
  },
}));

vi.mock('@/services/googleIntegrationService', () => ({
  googleIntegrationService: {
    initiateConnect: vi.fn(),
  },
}));

const READY_TO_SEND = {
  send_enabled: true,
  oauth_enabled: true,
  oauth_configured: true,
  connected: true,
  connection_status: 'connected',
  google_email: 'alice.verified@gmail.com',
  google_display_name: 'Alice Rao',
  gmail_send_authorized: true,
  gmail_readonly_authorized: true,
  requires_reauthorization: false,
  can_send: true,
  required_scope: 'https://www.googleapis.com/auth/gmail.send',
  reason_code: null,
  limits: {
    max_file_size_mb: 10,
    max_file_size_bytes: 10 * 1024 * 1024,
    max_attachments: 10,
    max_raw_message_bytes: 25 * 1024 * 1024,
    max_raw_message_mb: 25,
    max_recipients_total: 100,
    max_recipients_per_field: 50,
  },
};

const BASE_DRAFT = {
  id: '550e8400-e29b-41d4-a716-446655440000',
  from_email: 'alice.verified@gmail.com',
  to_recipients: ['bob@example.com'],
  cc_recipients: ['carol@example.com'],
  bcc_recipients: ['hidden-bcc@example.com'],
  subject: 'Q4 Launch Plan',
  body_html: '<p>Hello Bob, attached is our Q4 launch plan.</p>',
  body_text: 'Hello Bob, attached is our Q4 launch plan.',
  status: 'draft',
  attachments: [
    {
      id: 'att-uuid-1',
      original_filename: 'q4-plan.pdf',
      content_type: 'application/pdf',
      file_size: 204800,
    },
  ],
};

const PREVIEW_RESPONSE = {
  can_send: true,
  warnings: [],
  delivery_note:
    'Status reflects Gmail API submission acceptance only — Gmail does not guarantee recipient inbox placement, open, or read tracking.',
  preview: {
    draft_id: BASE_DRAFT.id,
    draft_version: 2,
    from_email: 'alice.verified@gmail.com',
    to_recipients: ['bob@example.com'],
    cc_recipients: ['carol@example.com'],
    bcc_recipients: ['hidden-bcc@example.com'],
    recipient_count: 3,
    duplicate_notices: [],
    subject: 'Q4 Launch Plan',
    body_html: '<p>Hello Bob, attached is our Q4 launch plan.</p>',
    body_text: 'Hello Bob, attached is our Q4 launch plan.',
    attachments: [
      {
        id: 'att-uuid-1',
        filename: 'q4-plan.pdf',
        content_type: 'application/pdf',
        file_size: 204800,
      },
    ],
    raw_attachments_bytes: 204800,
    estimated_mime_bytes: 285000,
    max_raw_message_bytes: 25 * 1024 * 1024,
  },
};

function renderWithProviders(ui, initialEntries = ['/app/email/compose']) {
  return render(
    <MemoryRouter initialEntries={initialEntries}>
      <ToastProvider>{ui}</ToastProvider>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.resetAllMocks();
  gmailService.getSendReadiness.mockResolvedValue(READY_TO_SEND);
  gmailService.previewSend.mockResolvedValue(PREVIEW_RESPONSE);
  emailService.updateDraft.mockResolvedValue({ data: { draft: BASE_DRAFT } });
  emailService.createDraft.mockResolvedValue({ data: { draft: BASE_DRAFT } });
  emailService.getAttachmentDownloadUrl.mockImplementation(
    (id) => `/api/v1/emails/attachments/${id}/download/`,
  );
});

describe('Phase 16 — ComposeEmail Real Gmail Sending', () => {
  it('displays verified read-only From address, duplicate recipient notice, and MIME size indicator', async () => {
    const dupDraft = {
      ...BASE_DRAFT,
      cc_recipients: ['bob@example.com', 'carol@example.com'],
    };
    renderWithProviders(<ComposeEmail initialDraft={dupDraft} />);

    await waitFor(() => {
      expect(screen.getByTestId('verified-gmail-sender-indicator')).toBeInTheDocument();
    });

    const fromInput = screen.getByLabelText(/^From$/i);
    expect(fromInput).toHaveValue('alice.verified@gmail.com');
    expect(fromInput).toHaveAttribute('readonly');

    expect(screen.getByTestId('duplicate-recipient-notice')).toHaveTextContent(
      /bob@example\.com appears in both TO and CC/i,
    );
    expect(screen.getByTestId('compose-mime-size-indicator')).toHaveTextContent(
      /Est\. encoded MIME size/i,
    );
  });

  it('opens authorization modal when gmail.send scope is missing and preserves draft_id on initiateConnect', async () => {
    gmailService.getSendReadiness.mockResolvedValue({
      ...READY_TO_SEND,
      gmail_send_authorized: false,
      can_send: false,
      reason_code: 'gmail_send_scope_required',
    });
    googleIntegrationService.initiateConnect.mockResolvedValue({
      authorization_url: null,
    });

    renderWithProviders(<ComposeEmail initialDraft={BASE_DRAFT} />);

    await waitFor(() => {
      expect(gmailService.getSendReadiness).toHaveBeenCalled();
    });

    fireEvent.click(screen.getByTestId('compose-send-button'));

    await waitFor(() => {
      expect(screen.getByTestId('gmail-send-permission-gate')).toBeInTheDocument();
    });
    expect(screen.getByText(/https:\/\/www\.googleapis\.com\/auth\/gmail\.send/)).toBeInTheDocument();
    expect(gmailService.sendEmail).not.toHaveBeenCalled();

    fireEvent.click(screen.getByTestId('authorize-gmail-send-btn'));

    await waitFor(() => {
      expect(googleIntegrationService.initiateConnect).toHaveBeenCalledWith({
        mode: 'authorize_gmail_send',
        returnTarget: 'compose',
        draftId: BASE_DRAFT.id,
      });
    });
  });

  it('opens authorization gate when Google account is disconnected', async () => {
    gmailService.getSendReadiness.mockResolvedValue({
      ...READY_TO_SEND,
      connected: false,
      google_email: null,
      gmail_send_authorized: false,
      gmail_readonly_authorized: false,
      can_send: false,
      reason_code: 'gmail_connection_required',
    });

    renderWithProviders(<ComposeEmail initialDraft={BASE_DRAFT} />);
    await waitFor(() => expect(gmailService.getSendReadiness).toHaveBeenCalled());

    fireEvent.click(screen.getByTestId('compose-send-button'));

    await waitFor(() => {
      expect(
        screen.getByText(/Connect your Google account to send emails/i),
      ).toBeInTheDocument();
    });
    expect(gmailService.previewSend).not.toHaveBeenCalled();
  });

  it('shows post-OAuth authorized banner without EVER auto-sending, and handles cancelled callback safely', async () => {
    const clearSpy = vi.fn();
    renderWithProviders(
      <ComposeEmail
        initialDraft={BASE_DRAFT}
        oauthStatusParam="gmail_send_authorized"
        onClearOAuthParams={clearSpy}
      />,
    );

    await waitFor(() => {
      expect(screen.getByTestId('compose-oauth-banner')).toHaveTextContent(
        /Gmail sending authorized/i,
      );
    });
    expect(screen.getByTestId('compose-oauth-banner')).toHaveTextContent(
      /never sends automatically/i,
    );
    expect(gmailService.sendEmail).not.toHaveBeenCalled();
    expect(clearSpy).toHaveBeenCalled();
    expect(screen.getByLabelText(/Subject/i)).toHaveValue('Q4 Launch Plan');
  });

  it('preserves draft and displays helpful warning when OAuth consent is cancelled', async () => {
    renderWithProviders(
      <ComposeEmail
        initialDraft={BASE_DRAFT}
        oauthStatusParam="cancelled"
        oauthErrorParam="gmail_send_scope_not_granted"
      />,
    );

    await waitFor(() => {
      expect(screen.getByTestId('compose-oauth-banner')).toHaveTextContent(
        /Authorization cancelled/i,
      );
    });
    expect(gmailService.sendEmail).not.toHaveBeenCalled();
    expect(screen.getByLabelText(/Subject/i)).toHaveValue('Q4 Launch Plan');
  });

  it('requires preview confirmation, prevents double-click duplicate sends, and displays exact success message', async () => {
    let resolveSend;
    gmailService.sendEmail.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveSend = resolve;
        }),
    );

    renderWithProviders(<ComposeEmail initialDraft={BASE_DRAFT} />);
    await waitFor(() => expect(screen.getByTestId('verified-gmail-sender-indicator')).toBeInTheDocument());

    fireEvent.click(screen.getByTestId('compose-send-button'));

    await waitFor(() => {
      expect(screen.getByTestId('send-confirmation-dialog')).toBeInTheDocument();
    });
    const confirmModal = screen.getByTestId('send-confirmation-dialog');
    expect(confirmModal).toHaveTextContent('bob@example.com');
    expect(confirmModal).toHaveTextContent('hidden-bcc@example.com');
    expect(confirmModal).toHaveTextContent('q4-plan.pdf');
    expect(confirmModal.textContent).not.toMatch(/\b(Delivered|Read by recipient|Opened)\b/);

    // Rapid double-click on Confirm & Send
    const confirmBtn = screen.getByTestId('confirm-send-email-btn');
    fireEvent.click(confirmBtn);
    fireEvent.click(confirmBtn);

    expect(gmailService.sendEmail).toHaveBeenCalledTimes(1);
    const sentPayload = gmailService.sendEmail.mock.calls[0][0];
    expect(sentPayload.confirmed_by_user).toBe(true);
    expect(sentPayload.idempotency_key).toMatch(/^mg-/);
    expect(sentPayload.expected_draft_version).toBe(2);

    resolveSend({
      message: SEND_ACCEPTED_MESSAGE,
      attempt: {
        id: 'attempt-1',
        status: 'sent',
        sender_email: 'alice.verified@gmail.com',
        subject: 'Q4 Launch Plan',
        provider_message_id: '18f1234abcd5678',
        provider_thread_id: '18f1234abcd0000',
        gmail_message_url: 'https://mail.google.com/mail/u/0/#sent/18f1234abcd5678',
        provider_accepted_at: '2026-12-05T18:00:00Z',
        mime_size_bytes: 285000,
      },
    });

    await waitFor(() => {
      expect(screen.getByTestId('send-result-dialog')).toHaveTextContent(
        'Email accepted by Gmail successfully.',
      );
    });
    expect(screen.getByTestId('send-result-dialog')).toHaveTextContent('18f1234abcd5678');
    const gmailLink = screen.getByTestId('open-in-gmail-link');
    expect(gmailLink).toHaveAttribute(
      'href',
      'https://mail.google.com/mail/u/0/#sent/18f1234abcd5678',
    );
    expect(gmailLink).toHaveAttribute('rel', 'noopener noreferrer');
  });

  it('preserves draft on failed send and supports safe retry with a fresh preview', async () => {
    gmailService.sendEmail.mockResolvedValueOnce({
      attempt: {
        id: 'attempt-failed-1',
        status: 'failed',
        sender_email: 'alice.verified@gmail.com',
        subject: 'Q4 Launch Plan',
        error_code: 'gmail_quota_exceeded',
        error_message: 'Daily Gmail sending quota reached.',
      },
    });

    renderWithProviders(<ComposeEmail initialDraft={BASE_DRAFT} />);
    await waitFor(() => expect(screen.getByTestId('verified-gmail-sender-indicator')).toBeInTheDocument());

    fireEvent.click(screen.getByTestId('compose-send-button'));
    await waitFor(() => expect(screen.getByTestId('confirm-send-email-btn')).toBeInTheDocument());
    fireEvent.click(screen.getByTestId('confirm-send-email-btn'));

    await waitFor(() => {
      expect(screen.getByTestId('send-result-dialog')).toHaveTextContent(
        /Daily Gmail sending quota reached/i,
      );
    });
    expect(screen.getByTestId('send-result-dialog')).toHaveTextContent(/preserved untouched/i);

    fireEvent.click(screen.getByTestId('retry-failed-send-btn'));
    await waitFor(() => {
      expect(gmailService.previewSend).toHaveBeenCalledTimes(2);
    });
    expect(screen.getByLabelText(/Subject/i)).toHaveValue('Q4 Launch Plan');
  });

  it('handles uncertain timeout outcome with NO auto-resend and read-only Check Status reconcile', async () => {
    gmailService.sendEmail.mockResolvedValueOnce({
      status: 202,
      message: 'Connection timed out before Gmail confirmed acceptance.',
      attempt: {
        id: 'attempt-unknown-1',
        status: 'unknown',
        sender_email: 'alice.verified@gmail.com',
        subject: 'Q4 Launch Plan',
      },
    });
    gmailService.reconcileSend.mockResolvedValueOnce({
      reconciled: true,
      message: 'Confirmed: Gmail accepted this email.',
      attempt: {
        id: 'attempt-unknown-1',
        status: 'sent',
        sender_email: 'alice.verified@gmail.com',
        subject: 'Q4 Launch Plan',
        provider_message_id: '18f9999found',
      },
    });

    renderWithProviders(<ComposeEmail initialDraft={BASE_DRAFT} />);
    await waitFor(() => expect(screen.getByTestId('verified-gmail-sender-indicator')).toBeInTheDocument());

    fireEvent.click(screen.getByTestId('compose-send-button'));
    await waitFor(() => expect(screen.getByTestId('confirm-send-email-btn')).toBeInTheDocument());
    fireEvent.click(screen.getByTestId('confirm-send-email-btn'));

    await waitFor(() => {
      expect(screen.getByTestId('send-result-dialog')).toHaveTextContent(
        /did NOT retry automatically/i,
      );
    });
    expect(gmailService.sendEmail).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByTestId('reconcile-send-status-btn'));
    await waitFor(() => {
      expect(gmailService.reconcileSend).toHaveBeenCalledWith('attempt-unknown-1');
    });
    // Reconcile NEVER triggers sendEmail again
    expect(gmailService.sendEmail).toHaveBeenCalledTimes(1);
    await waitFor(() => {
      expect(screen.getByTestId('send-result-dialog')).toHaveTextContent(SEND_ACCEPTED_MESSAGE);
    });
  });
});

describe('Phase 16 — SentEmailsPage History, Filters & Details', () => {
  const SAMPLE_ITEMS = [
    {
      id: 'sent-1',
      status: 'sent',
      subject: 'Board Update',
      sender_email: 'alice.verified@gmail.com',
      to_recipients: ['exec@example.com'],
      cc_recipients: [],
      bcc_count: 1,
      recipient_count: 2,
      has_attachments: true,
      attachment_count: 1,
      mime_size_bytes: 512000,
      is_reconciled_with_gmail_sync: true,
      provider_message_id: '18f8888board',
      provider_accepted_at: '2026-12-05T15:00:00Z',
    },
    {
      id: 'sent-2',
      status: 'unknown',
      subject: 'Pending Timeout Email',
      sender_email: 'alice.verified@gmail.com',
      to_recipients: ['partner@example.com'],
      cc_recipients: [],
      bcc_count: 0,
      recipient_count: 1,
      has_attachments: false,
      attachment_count: 0,
      mime_size_bytes: 2048,
      is_reconciled_with_gmail_sync: false,
      requested_at: '2026-12-05T16:00:00Z',
    },
  ];

  const SAMPLE_LIST_RESPONSE = {
    items: SAMPLE_ITEMS,
    summary: { total: 2, sent: 1, failed: 0, uncertain: 1, in_progress: 0 },
    pagination: {
      page: 1,
      page_size: 20,
      total_count: 2,
      total_pages: 1,
      has_next: false,
      has_previous: false,
    },
  };

  function renderSentPage(initialPath = '/app/email/sent') {
    return render(
      <MemoryRouter initialEntries={[initialPath]}>
        <ToastProvider>
          <Routes>
            <Route path="/app/email/sent" element={<SentEmailsPage />} />
            <Route path="/app/email/sent/:attemptId" element={<SentEmailsPage />} />
          </Routes>
        </ToastProvider>
      </MemoryRouter>,
    );
  }

  it('renders sent history list, selects item to inspect sender-only BCC and safe Gmail link, and supports search/filters', async () => {
    gmailService.listSentEmails.mockResolvedValue(SAMPLE_LIST_RESPONSE);
    gmailService.searchSentEmails.mockResolvedValue({
      ...SAMPLE_LIST_RESPONSE,
      items: [SAMPLE_ITEMS[0]],
    });
    gmailService.getSentEmailDetail.mockResolvedValue({
      ...SAMPLE_ITEMS[0],
      bcc_recipients: ['secret-board@example.com'],
      bcc_visibility_note: 'Visible only to you as the sender.',
      body_preview_snippet: 'Summary of Q4 highlights.',
      attachment_metadata: [
        { filename: 'board-deck.pdf', content_type: 'application/pdf', file_size: 400000 },
      ],
      provider_thread_id: '18f8888thread',
      rfc_message_id: '<mg-sent-1@gmail.com>',
    });

    renderSentPage();

    await waitFor(() => {
      expect(screen.getByTestId('sent-email-row-sent-1')).toBeInTheDocument();
    });
    expect(screen.getByTestId('sent-email-row-sent-2')).toBeInTheDocument();

    fireEvent.click(screen.getByTestId('sent-email-row-sent-1'));

    await waitFor(() => {
      expect(screen.getByTestId('sent-email-details')).toBeInTheDocument();
    });
    expect(screen.getByTestId('sent-detail-bcc')).toHaveTextContent('secret-board@example.com');
    expect(screen.getByTestId('sent-email-details')).toHaveTextContent('board-deck.pdf');
    expect(screen.getByTestId('sent-detail-open-gmail-link')).toHaveAttribute(
      'href',
      'https://mail.google.com/mail/u/0/#sent/18f8888board',
    );

    // Search invokes searchSentEmails
    fireEvent.change(screen.getByLabelText(/^Search$/i), { target: { value: 'Board' } });
    await waitFor(() => {
      expect(gmailService.searchSentEmails).toHaveBeenCalled();
    });

    // Status filter
    fireEvent.change(screen.getByLabelText(/^Status$/i), { target: { value: 'unknown' } });
    await waitFor(() => {
      expect(gmailService.searchSentEmails).toHaveBeenLastCalledWith(
        expect.objectContaining({ status: 'unknown' }),
        expect.any(Object),
      );
    });
  });

  it('supports read-only Check Status reconciliation on uncertain sent record', async () => {
    gmailService.listSentEmails.mockResolvedValue(SAMPLE_LIST_RESPONSE);
    gmailService.getSentEmailDetail.mockResolvedValue({
      ...SAMPLE_ITEMS[1],
      can_reconcile: true,
    });
    gmailService.reconcileSend.mockResolvedValue({
      reconciled: false,
      message: 'Message not found in Gmail yet. Check your Gmail Sent folder before resending.',
      attempt: { ...SAMPLE_ITEMS[1], can_reconcile: true },
    });

    renderSentPage('/app/email/sent/sent-2');

    await waitFor(() => {
      expect(screen.getByTestId('sent-detail-reconcile-btn')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByTestId('sent-detail-reconcile-btn'));

    await waitFor(() => {
      expect(gmailService.reconcileSend).toHaveBeenCalledWith('sent-2');
      expect(screen.getByTestId('sent-detail-reconcile-notice')).toHaveTextContent(
        /Check your Gmail Sent folder/i,
      );
    });
  });

  it('renders clean empty and error states', async () => {
    gmailService.listSentEmails.mockResolvedValueOnce({
      items: [],
      summary: { total: 0, sent: 0, failed: 0, uncertain: 0, in_progress: 0 },
      pagination: { page: 1, page_size: 20, total_count: 0, total_pages: 1, has_next: false, has_previous: false },
    });

    const { unmount } = renderSentPage();
    await waitFor(() => {
      expect(screen.getByText(/No sent emails yet/i)).toBeInTheDocument();
    });
    unmount();

    gmailService.listSentEmails.mockRejectedValueOnce(new Error('Network unavailable'));
    renderSentPage();
    await waitFor(() => {
      expect(screen.getByText(/Could not load sent emails/i)).toBeInTheDocument();
      expect(screen.getByText(/Network unavailable/i)).toBeInTheDocument();
    });
  });
});
