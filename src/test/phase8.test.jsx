import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '@/context/AuthContext';
import { UserProfileProvider } from '@/context/UserProfileContext';
import { ToastProvider } from '@/context/ToastContext';
import { ThemeProvider } from '@/context/ThemeContext';
import { SidebarProvider } from '@/context/SidebarContext';
import RecipientInput from '@/components/email/RecipientInput';
import RichTextEditor from '@/components/email/RichTextEditor';
import ComposeEmail from '@/components/email/ComposeEmail';
import DraftsPage from '@/pages/app/email/DraftsPage';
import LoginPage from '@/pages/auth/LoginPage';
import { authService } from '@/services/authService';
import { profileService } from '@/services/profileService';
import { emailService } from '@/services/emailService';
import { sanitizeEmailHtml } from '@/utils/sanitizeEmailContent';
import {
  mergeUniqueRecipients,
  validateAttachmentFile,
  validateHyperlinkUrl,
} from '@/utils/emailValidation';

vi.mock('@/services/authService', () => ({
  authService: {
    fetchCsrf: vi.fn(),
    register: vi.fn(),
    verifyEmail: vi.fn(),
    resendOtp: vi.fn(),
    login: vi.fn(),
    demoLogin: vi.fn(),
    getCurrentUser: vi.fn(),
    refresh: vi.fn(),
    logout: vi.fn(),
    requestPasswordReset: vi.fn(),
    confirmPasswordReset: vi.fn(),
    getDemoConfig: vi.fn(),
  },
}));

vi.mock('@/services/profileService', () => ({
  resolveAvatarUrl: (path) => (path ? `http://localhost:8000${path}` : ''),
  profileService: {
    getProfile: vi.fn(),
    getPreferences: vi.fn(),
  },
}));

vi.mock('@/services/emailService', () => ({
  emailService: {
    listDrafts: vi.fn(),
    searchDrafts: vi.fn(),
    getDraft: vi.fn(),
    createDraft: vi.fn(),
    updateDraft: vi.fn(),
    deleteDraft: vi.fn(),
    uploadAttachment: vi.fn(),
    deleteAttachment: vi.fn(),
    getAttachmentDownloadUrl: vi.fn(
      (id) => `http://localhost:8000/api/v1/emails/attachments/${id}/download/`,
    ),
  },
}));

const BASE_USER = {
  id: 'user-801',
  full_name: 'Maya Lin',
  first_name: 'Maya',
  last_name: 'Lin',
  email: 'maya@mailgenius.local',
  is_email_verified: true,
  is_active: true,
  role: 'individual',
  onboarding_completed: true,
};

const SAMPLE_DRAFTS = [
  {
    id: 'draft-1',
    from_email: 'maya@mailgenius.local',
    to_recipients: ['client@acme.com'],
    cc_recipients: ['lead@acme.com'],
    bcc_recipients: [],
    subject: 'Q4 Product Roadmap Update',
    body_html: '<p>Hello team, here is the <strong>Q4 roadmap</strong> summary.</p>',
    body_text: 'Hello team, here is the Q4 roadmap summary.',
    word_count: 8,
    character_count: 44,
    status: 'draft',
    is_starred: true,
    version: 2,
    attachments: [
      {
        id: 'att-1',
        original_filename: 'roadmap-q4.pdf',
        content_type: 'application/pdf',
        file_size: 48200,
        uploaded_at: '2026-12-05T08:15:00Z',
        download_url: 'http://localhost:8000/api/v1/emails/attachments/att-1/download/',
      },
    ],
    attachment_count: 1,
    created_at: '2026-12-05T08:00:00Z',
    updated_at: '2026-12-05T08:30:00Z',
  },
  {
    id: 'draft-2',
    from_email: 'maya@mailgenius.local',
    to_recipients: ['hiring@startup.io'],
    cc_recipients: [],
    bcc_recipients: [],
    subject: 'Interview Follow-up Note',
    body_html: '<p>Thank you for speaking with me today.</p>',
    body_text: 'Thank you for speaking with me today.',
    word_count: 7,
    character_count: 37,
    status: 'ready',
    is_starred: false,
    version: 1,
    attachments: [],
    attachment_count: 0,
    created_at: '2026-12-04T15:00:00Z',
    updated_at: '2026-12-04T15:10:00Z',
  },
];

function renderWithProviders(ui, { initialEntries = ['/app/email/drafts'], user = BASE_USER } = {}) {
  if (user) {
    authService.getCurrentUser.mockResolvedValue({ success: true, data: { user } });
  } else {
    authService.getCurrentUser.mockRejectedValue({ status: 401, message: 'Unauthorized' });
  }

  return render(
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <UserProfileProvider>
            <SidebarProvider>
              <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
            </SidebarProvider>
          </UserProfileProvider>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
  authService.getDemoConfig.mockResolvedValue({
    success: true,
    data: { enabled: false, account_ready: false },
  });
  profileService.getProfile.mockResolvedValue({
    success: true,
    data: { profile: { onboarding_completed: true }, user: BASE_USER },
  });
  profileService.getPreferences.mockResolvedValue({
    success: true,
    data: { preferences: { theme: 'light' } },
  });
  emailService.listDrafts.mockResolvedValue({
    success: true,
    data: {
      count: SAMPLE_DRAFTS.length,
      next: null,
      previous: null,
      results: SAMPLE_DRAFTS,
    },
  });
  emailService.createDraft.mockImplementation(async (payload) => ({
    success: true,
    data: {
      draft: {
        id: 'draft-created-1',
        ...payload,
        body_text: 'Saved body',
        word_count: 2,
        character_count: 10,
        attachments: [],
        attachment_count: 0,
        created_at: '2026-12-05T09:00:00Z',
        updated_at: '2026-12-05T09:00:00Z',
      },
    },
  }));
  emailService.updateDraft.mockImplementation(async (id, payload) => ({
    success: true,
    data: {
      draft: {
        ...SAMPLE_DRAFTS[0],
        ...payload,
        id,
        updated_at: '2026-12-05T09:05:00Z',
      },
    },
  }));
  emailService.deleteDraft.mockResolvedValue({ success: true, data: null });
  emailService.deleteAttachment.mockResolvedValue({ success: true, data: null });
});

describe('Phase 8 — Security Sanitization & Validation Utilities', () => {
  it('strips scripts, event handlers, javascript: URLs, and unsafe CSS while preserving safe formatting', () => {
    const dirty =
      '<p style="color:#4f46e5;background-image:url(javascript:alert(1))"><strong>Hello</strong> ' +
      '<a href="javascript:alert(1)">Bad</a> ' +
      '<a href="https://mailgenius.ai">Good</a></p>' +
      '<script>alert("xss")</script><img src=x onerror=alert(1) />';

    const clean = sanitizeEmailHtml(dirty);
    expect(clean).not.toContain('<script');
    expect(clean).not.toContain('onerror');
    expect(clean).not.toContain('javascript:');
    expect(clean).not.toContain('background-image');
    expect(clean).toContain('<strong>Hello</strong>');
    expect(clean).toContain('href="https://mailgenius.ai"');
    expect(clean).toContain('rel="noopener noreferrer"');
  });

  it('validates recipient lists, hyperlink protocols, and attachment safety rules', () => {
    const merged = mergeUniqueRecipients(
      ['alice@company.com'],
      'alice@company.com, Bob@Company.com; bad-email',
    );
    expect(merged.nextList).toEqual(['alice@company.com', 'bob@company.com']);
    expect(merged.duplicates).toEqual(['alice@company.com']);
    expect(merged.invalid).toEqual(['bad-email']);

    expect(validateHyperlinkUrl('javascript:alert(1)').valid).toBe(false);
    expect(validateHyperlinkUrl('https://example.com/docs').valid).toBe(true);
    expect(validateHyperlinkUrl('mailto:team@example.com').valid).toBe(true);

    const exeFile = new File(['MZ'], 'payload.exe', { type: 'application/octet-stream' });
    expect(validateAttachmentFile(exeFile, []).valid).toBe(false);

    const svgFile = new File(['<svg></svg>'], 'icon.svg', { type: 'image/svg+xml' });
    expect(validateAttachmentFile(svgFile, []).valid).toBe(false);

    const pdfFile = new File(['%PDF-1.4 content'], 'proposal.pdf', { type: 'application/pdf' });
    expect(validateAttachmentFile(pdfFile, []).valid).toBe(true);
  });
});

describe('Phase 8 — Recipient Management & Rich Text Editor', () => {
  it('adds recipients via Enter and comma, prevents duplicates, shows validation errors, and removes chips', async () => {
    const user = userEvent.setup();
    const collected = [];
    let current = [];

    const { rerender } = render(
      <RecipientInput
        label="To"
        value={current}
        onChange={(next) => {
          current = next;
          collected.push(next);
        }}
      />,
    );

    const input = screen.getByLabelText('To');
    await user.type(input, 'first@acme.com{Enter}');
    expect(current).toEqual(['first@acme.com']);

    rerender(
      <RecipientInput
        label="To"
        value={current}
        onChange={(next) => {
          current = next;
        }}
      />,
    );

    // Invalid email triggers helpful inline error
    await user.type(input, 'not-an-email{Enter}');
    expect(screen.getByRole('alert')).toHaveTextContent(/not a valid email address/i);

    // Clear and add comma-separated list including duplicate
    await user.clear(input);
    await user.type(input, 'first@acme.com, second@acme.com,');
    expect(current).toEqual(['first@acme.com', 'second@acme.com']);

    rerender(
      <RecipientInput
        label="To"
        value={current}
        onChange={(next) => {
          current = next;
        }}
      />,
    );

    await user.click(screen.getByRole('button', { name: /remove second@acme\.com/i }));
    expect(current).toEqual(['first@acme.com']);
  });

  it('mounts TipTap rich-text editor with formatting toolbar, link URL validation, and word/character count', async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();

    render(<RichTextEditor value="<p>Hello world</p>" onChange={onChange} />);

    expect(screen.getByRole('toolbar', { name: /email formatting toolbar/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /^bold$/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /^italic$/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /^underline$/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /bullet list/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /numbered list/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /blockquote/i })).toBeInTheDocument();
    expect(screen.getByTestId('editor-word-count')).toHaveTextContent('2 words');
    expect(screen.getByTestId('editor-char-count')).toHaveTextContent('11 characters');

    // Open hyperlink popover and verify unsafe protocol is rejected
    await user.click(screen.getByRole('button', { name: /insert link/i }));
    const urlInput = screen.getByLabelText(/hyperlink url/i);
    await user.type(urlInput, 'javascript:alert(1)');
    await user.click(screen.getByRole('button', { name: /^apply$/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/only https:\/\/, http:\/\/, and mailto:/i);
  });
});

describe('Phase 8 — Compose Email, Autosave, Attachments & Preview', () => {
  it('supports CC/BCC toggles, manual Save Draft, Preview modal, Expand/Collapse, and attachment upload/removal', async () => {
    const user = userEvent.setup();
    emailService.uploadAttachment.mockResolvedValue({
      success: true,
      data: {
        attachment: {
          id: 'att-new-1',
          original_filename: 'brief.pdf',
          content_type: 'application/pdf',
          file_size: 2048,
          uploaded_at: '2026-12-05T09:02:00Z',
          download_url: 'http://localhost:8000/api/v1/emails/attachments/att-new-1/download/',
        },
      },
    });

    renderWithProviders(<ComposeEmail />);

    // Toggle CC and BCC fields open
    await user.click(screen.getByRole('button', { name: /^cc$/i }));
    await user.click(screen.getByRole('button', { name: /^bcc$/i }));
    expect(screen.getByLabelText('CC')).toBeInTheDocument();
    expect(screen.getByLabelText('BCC')).toBeInTheDocument();

    // Add To recipient & subject
    await user.type(screen.getByLabelText('To'), 'partner@example.com{Enter}');
    await user.type(screen.getByLabelText('Subject'), 'Quarterly Review Agenda');

    // Manual save creates draft once
    await user.click(screen.getByRole('button', { name: /save draft/i }));
    await waitFor(() => {
      expect(emailService.createDraft).toHaveBeenCalledWith(
        expect.objectContaining({
          to_recipients: ['partner@example.com'],
          subject: 'Quarterly Review Agenda',
        }),
      );
    });
    expect(screen.getByTestId('autosave-status')).toHaveTextContent(/saved/i);

    // Upload a valid PDF attachment
    const fileInput = screen.getByLabelText(/choose attachment files/i);
    const pdf = new File(['%PDF-1.4 test'], 'brief.pdf', { type: 'application/pdf' });
    await user.upload(fileInput, pdf);

    await waitFor(() => {
      expect(emailService.uploadAttachment).toHaveBeenCalledTimes(1);
      expect(screen.getByText('brief.pdf')).toBeInTheDocument();
    });

    // Open Preview modal and verify rendered subject & recipient
    await user.click(screen.getByRole('button', { name: /^preview$/i }));
    const dialog = await screen.findByRole('dialog');
    expect(dialog).toHaveTextContent('Quarterly Review Agenda');
    expect(dialog).toHaveTextContent('partner@example.com');
    await user.click(screen.getByRole('button', { name: /close preview/i }));

    // Toggle expand/collapse
    const expandBtn = screen.getByRole('button', { name: /expand editor/i });
    await user.click(expandBtn);
    expect(screen.getByRole('button', { name: /collapse editor/i })).toBeInTheDocument();

    // Remove uploaded attachment
    await user.click(screen.getByRole('button', { name: /remove brief\.pdf/i }));
    await waitFor(() => {
      expect(emailService.deleteAttachment).toHaveBeenCalledWith('att-new-1');
    });
  });

  it('prompts confirmation before discarding a draft and deletes it from backend', async () => {
    const user = userEvent.setup();
    const onDeleted = vi.fn();

    renderWithProviders(
      <ComposeEmail initialDraft={SAMPLE_DRAFTS[0]} onDraftDeleted={onDeleted} />,
    );

    await user.click(screen.getByRole('button', { name: /^discard$/i }));
    const dialog = await screen.findByRole('dialog');
    expect(dialog).toHaveTextContent(/discard email draft/i);

    await user.click(screen.getByRole('button', { name: /discard draft/i }));
    await waitFor(() => {
      expect(emailService.deleteDraft).toHaveBeenCalledWith('draft-1');
      expect(onDeleted).toHaveBeenCalledWith('draft-1');
    });
  });
});

describe('Phase 8 — Email Workspace, Search, Filters, Preview & Deletion', () => {
  it('loads drafts, previews selected email with attachments, filters by status, and searches', async () => {
    const user = userEvent.setup();

    renderWithProviders(
      <Routes>
        <Route path="/app/email/drafts" element={<DraftsPage />} />
      </Routes>,
      { initialEntries: ['/app/email/drafts'] },
    );

    await waitFor(() => {
      expect(screen.getAllByText('Q4 Product Roadmap Update').length).toBeGreaterThan(0);
    });

    // Selected draft preview displays attachments and sanitized HTML body
    expect(await screen.findByText('roadmap-q4.pdf')).toBeInTheDocument();
    expect(screen.getByTestId('email-preview-body')).toHaveTextContent(/q4 roadmap summary/i);

    // Filter by "Ready" status tab
    await user.click(screen.getByRole('tab', { name: /^ready$/i }));
    await waitFor(() => {
      expect(emailService.listDrafts).toHaveBeenCalledWith(
        expect.objectContaining({ status: 'ready' }),
      );
    });

    // Search drafts
    const searchInput = screen.getByLabelText(/search email drafts/i);
    await user.type(searchInput, 'Roadmap');
    await waitFor(() => {
      expect(emailService.listDrafts).toHaveBeenCalledWith(
        expect.objectContaining({ q: 'Roadmap' }),
      );
    });
  });

  it('shows honest error state with retry when loading drafts fails', async () => {
    emailService.listDrafts.mockRejectedValueOnce({
      message: 'Draft service temporarily unavailable.',
    });

    renderWithProviders(
      <Routes>
        <Route path="/app/email/drafts" element={<DraftsPage />} />
      </Routes>,
    );

    await waitFor(() => {
      expect(screen.getByText(/draft service temporarily unavailable/i)).toBeInTheDocument();
    });
    expect(screen.getByRole('button', { name: /try again/i })).toBeInTheDocument();
  });
});

describe('Phase 8 — Hardened Demo Account Login UI', () => {
  it('shows clean error feedback if server-side demo login fails', async () => {
    const user = userEvent.setup();

    authService.getDemoConfig.mockResolvedValue({
      success: true,
      data: { enabled: true, account_ready: false },
    });
    authService.demoLogin.mockRejectedValueOnce({
      status: 503,
      message: 'Demo account has not been seeded yet.',
    });

    renderWithProviders(
      <Routes>
        <Route path="/login" element={<LoginPage />} />
      </Routes>,
      { initialEntries: ['/login'], user: null },
    );

    const demoBtn = await screen.findByRole('button', { name: /login with demo account/i });
    expect(screen.getByText('OR')).toBeInTheDocument();

    await user.click(demoBtn);

    await waitFor(() => {
      expect(screen.getByText(/demo account has not been seeded yet/i)).toBeInTheDocument();
    });
  });
});
