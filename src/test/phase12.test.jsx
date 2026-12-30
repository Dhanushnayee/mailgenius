import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { ThemeProvider } from '@/context/ThemeContext';
import { ToastProvider } from '@/context/ToastContext';
import { AuthProvider } from '@/context/AuthContext';
import SmartReplyPage from '@/pages/app/ai/SmartReplyPage';
import EmailSummarizerPage from '@/pages/app/ai/EmailSummarizerPage';
import EmailTranslatorPage from '@/pages/app/ai/EmailTranslatorPage';
import SubjectGeneratorPage from '@/pages/app/ai/SubjectGeneratorPage';
import ComposeEmail from '@/components/email/ComposeEmail';
import { authService } from '@/services/authService';
import { profileService } from '@/services/profileService';
import { aiSmartReplyService } from '@/services/aiSmartReplyService';
import { aiSummarizationService } from '@/services/aiSummarizationService';
import { aiTranslationService } from '@/services/aiTranslationService';
import { aiSubjectService } from '@/services/aiSubjectService';
import { emailService } from '@/services/emailService';
import {
  SMART_REPLY_OBJECTIVES,
  SUBJECT_CATEGORIES,
  SUMMARY_FORMATS,
  SUMMARY_LENGTHS,
  TRANSLATION_LANGUAGES,
  TRANSLATION_MODES,
} from '@/constants/phase12Tools';

vi.mock('@/services/authService', () => ({
  authService: {
    fetchCsrf: vi.fn(),
    getCurrentUser: vi.fn(),
    logout: vi.fn(),
    getDemoConfig: vi.fn(),
  },
}));

vi.mock('@/services/profileService', () => ({
  profileService: {
    getProfile: vi.fn(),
  },
}));

vi.mock('@/services/aiSmartReplyService', () => ({
  aiSmartReplyService: {
    generateReplies: vi.fn(),
  },
}));

vi.mock('@/services/aiSummarizationService', () => ({
  aiSummarizationService: {
    summarizeEmail: vi.fn(),
  },
}));

vi.mock('@/services/aiTranslationService', () => ({
  aiTranslationService: {
    translateEmail: vi.fn(),
  },
}));

vi.mock('@/services/aiSubjectService', () => ({
  aiSubjectService: {
    generateSubjects: vi.fn(),
  },
}));

vi.mock('@/services/emailService', () => ({
  emailService: {
    createDraft: vi.fn(),
    updateDraft: vi.fn(),
    deleteDraft: vi.fn(),
    uploadAttachment: vi.fn(),
    deleteAttachment: vi.fn(),
  },
}));

const MOCK_USER = {
  id: 'user-p12',
  email: 'intel@mailgenius.dev',
  full_name: 'Avery Patel',
  first_name: 'Avery',
  last_name: 'Patel',
  is_email_verified: true,
  is_active: true,
  role: 'individual',
  is_staff: false,
  onboarding_completed: true,
};

function renderWithProviders(ui, { route = '/app/ai/smart-reply' } = {}) {
  return render(
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={[route]}>{ui}</MemoryRouter>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>,
  );
}

const SMART_REPLY_RESPONSE = {
  success: true,
  data: {
    record_id: 'rec-sr-1',
    ai_request_id: 'req-sr-1',
    draft_id: null,
    objective: 'positive_response',
    replies: [
      {
        index: 0,
        approach: 'Concise Confirmation',
        body_text: 'Hi Maya,\n\nThursday at 3 PM works well for me. Please send the meeting link.\n\nBest,\nAvery',
        body_html:
          '<p>Hi Maya,</p><p>Thursday at 3 PM works well for me. Please send the meeting link.</p><p>Best,<br />Avery</p>',
        notes: 'Confirms availability and requests missing link.',
        word_count: 16,
        char_count: 89,
      },
      {
        index: 1,
        approach: 'Warm Collaborative',
        body_text: 'Hello Maya,\n\nI would be glad to review the Q3 roadmap on Thursday at 3 PM.\n\nRegards,\nAvery',
        body_html:
          '<p>Hello Maya,</p><p>I would be glad to review the Q3 roadmap on Thursday at 3 PM.</p><p>Regards,<br />Avery</p>',
        notes: 'Adds collaborative phrasing.',
        word_count: 18,
        char_count: 93,
      },
    ],
    missing_information: ['Calendar invite or video call link'],
    used_personalization: [],
    provider: 'gemini',
    model: 'gemini-2.5-flash',
    prompt_name: 'smart_reply',
    prompt_version: '1.0.0',
    duration_ms: 310,
    usage_metadata: { input_tokens: 120, output_tokens: 90, total_tokens: 210 },
    idempotent_replay: false,
  },
};

const SUMMARY_RESPONSE = {
  success: true,
  data: {
    record_id: 'rec-sum-1',
    ai_request_id: 'req-sum-1',
    draft_id: null,
    summary_format: 'executive',
    summary_length: 'short',
    summary: 'The product launch is scheduled for July 8 pending final QA sign-off from Priya.',
    summary_html:
      '<p>The product launch is scheduled for July 8 pending final QA sign-off from Priya.</p>',
    key_points: ['Launch target is July 8', 'QA checklist must be finalized by July 5'],
    important_dates: ['July 5', 'July 8'],
    people: ['Priya Sharma', 'Devon Brooks'],
    decisions: ['Hold launch window on July 8'],
    action_items: [
      {
        description: 'Share final QA sign-off report',
        owner: 'Priya Sharma',
        due_date: 'July 5',
        status: 'In progress',
      },
      {
        description: 'Confirm customer release email copy',
        owner: null,
        due_date: null,
        status: null,
      },
    ],
    pending_questions: ['Will support extend weekend hours?'],
    warnings: [],
    original_word_count: 112,
    summary_word_count: 14,
    summary_char_count: 82,
    provider: 'gemini',
    model: 'gemini-2.5-flash',
    prompt_name: 'email_summarization',
    prompt_version: '1.0.0',
    duration_ms: 280,
    usage_metadata: { input_tokens: 180, output_tokens: 110, total_tokens: 290 },
    idempotent_replay: false,
  },
};

const TRANSLATION_RESPONSE = {
  success: true,
  data: {
    record_id: 'rec-tr-1',
    ai_request_id: 'req-tr-1',
    draft_id: null,
    source_language: 'English',
    source_language_code: 'en',
    auto_detected: true,
    target_language: 'Arabic',
    target_language_code: 'ar',
    target_language_rtl: true,
    translation_mode: 'professional',
    original_text: 'Hi Priya, invoice #4421 ($1,250) is due May 10.',
    translated_text: 'مرحباً Priya، الفاتورة #4421 ($1,250) مستحقة في May 10.',
    translated_html: '<p>مرحباً Priya، الفاتورة #4421 ($1,250) مستحقة في May 10.</p>',
    original_word_count: 9,
    original_char_count: 47,
    translated_word_count: 9,
    translated_char_count: 55,
    warnings: [],
    provider: 'gemini',
    model: 'gemini-2.5-flash',
    prompt_name: 'email_translation',
    prompt_version: '1.0.0',
    duration_ms: 295,
    usage_metadata: { input_tokens: 95, output_tokens: 70, total_tokens: 165 },
    idempotent_replay: false,
  },
};

const SUBJECT_RESPONSE = {
  success: true,
  data: {
    record_id: 'rec-subj-1',
    ai_request_id: 'req-subj-1',
    draft_id: null,
    category: 'professional',
    subjects: [
      {
        index: 0,
        text: 'Q3 Roadmap Review — Thursday 3 PM Confirmation',
        reason: 'Clearly states the meeting topic and time.',
        char_count: 46,
        mobile_friendly: true,
      },
      {
        index: 1,
        text: 'Agenda & Timeline for Thursday Roadmap Review',
        reason: 'Highlights preparation items.',
        char_count: 45,
        mobile_friendly: true,
      },
      {
        index: 2,
        text: 'Confirming Q3 Roadmap Discussion on Thursday',
        reason: 'Direct confirmation framing.',
        char_count: 44,
        mobile_friendly: true,
      },
      {
        index: 3,
        text: 'Q3 Roadmap Priorities & Release Schedule Review',
        reason: 'Focuses on key deliverables.',
        char_count: 47,
        mobile_friendly: true,
      },
    ],
    provider: 'gemini',
    model: 'gemini-2.5-flash',
    prompt_name: 'email_subject',
    prompt_version: '1.0.0',
    duration_ms: 240,
    usage_metadata: { input_tokens: 88, output_tokens: 82, total_tokens: 170 },
    idempotent_replay: false,
  },
};

describe('Phase 12 — Smart Reply, Summarization, Translation & Subject Generator', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: { writeText: vi.fn().mockResolvedValue(undefined) },
    });
    authService.fetchCsrf.mockResolvedValue({ success: true });
    authService.getCurrentUser.mockResolvedValue({
      success: true,
      data: { user: MOCK_USER },
    });
    profileService.getProfile.mockResolvedValue({
      success: true,
      data: {
        profile: {
          full_name: 'Avery Patel',
          job_title: 'Product Lead',
          company: 'Northstar Labs',
        },
      },
    });
    emailService.updateDraft.mockImplementation(async (id, payload) => ({
      success: true,
      data: { draft: { id, ...payload, updated_at: '2026-12-05T10:00:00Z' } },
    }));
    emailService.createDraft.mockImplementation(async (payload) => ({
      success: true,
      data: { draft: { id: 'draft-created-p12', ...payload, updated_at: '2026-12-05T10:00:00Z' } },
    }));
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('exposes complete Phase 12 frontend catalogs matching backend contracts', () => {
    expect(SMART_REPLY_OBJECTIVES).toHaveLength(14);
    expect(SUMMARY_FORMATS).toHaveLength(6);
    expect(SUMMARY_LENGTHS).toHaveLength(4);
    expect(TRANSLATION_LANGUAGES).toHaveLength(20);
    expect(TRANSLATION_MODES).toHaveLength(5);
    expect(SUBJECT_CATEGORIES).toHaveLength(10);
  });

  it('Smart Reply page: validates input, generates 1-3 replies, supports inline edit, copy, regenerate & alternative angle', async () => {
    aiSmartReplyService.generateReplies.mockResolvedValue(SMART_REPLY_RESPONSE);

    renderWithProviders(<SmartReplyPage />, { route: '/app/ai/smart-reply' });
    expect(screen.getByRole('heading', { name: 'Smart Reply' })).toBeInTheDocument();

    // Empty submit triggers validation
    fireEvent.click(screen.getByRole('button', { name: /Generate Smart Reply/i }));
    expect(screen.getByText(/Please paste at least 5 characters/i)).toBeInTheDocument();

    // Paste email & select objective
    fireEvent.change(screen.getByLabelText(/Original email to reply to/i), {
      target: { value: 'Hi Avery, can we meet Thursday at 3 PM to review the Q3 roadmap?' },
    });
    fireEvent.click(screen.getByRole('radio', { name: /Positive Response/i }));
    fireEvent.click(screen.getByRole('button', { name: /Generate Smart Reply/i }));

    await waitFor(() => {
      expect(aiSmartReplyService.generateReplies).toHaveBeenCalledWith(
        expect.objectContaining({
          email_content: 'Hi Avery, can we meet Thursday at 3 PM to review the Q3 roadmap?',
          objective: 'positive_response',
          variation_count: 2,
        }),
        expect.objectContaining({ idempotencyKey: expect.stringMatching(/^sr_/) }),
      );
    });

    // Both variations + missing info render
    expect(screen.getByTestId('smart-reply-results')).toBeInTheDocument();
    expect(screen.getByTestId('smart-reply-card-0')).toHaveTextContent('Concise Confirmation');
    expect(screen.getByTestId('smart-reply-card-1')).toHaveTextContent('Warm Collaborative');
    expect(screen.getByText(/Calendar invite or video call link/i)).toBeInTheDocument();

    // Inline edit before copy
    const firstCard = screen.getByTestId('smart-reply-card-0');
    fireEvent.click(within(firstCard).getByRole('button', { name: /Edit before insert/i }));
    const editBox = within(firstCard).getByRole('textbox');
    fireEvent.change(editBox, { target: { value: 'Hi Maya, Thursday at 3 PM works great!' } });
    fireEvent.click(within(firstCard).getByRole('button', { name: /Done editing/i }));
    expect(firstCard).toHaveTextContent('Hi Maya, Thursday at 3 PM works great!');

    // Copy edited text
    fireEvent.click(within(firstCard).getByRole('button', { name: /Copy Reply/i }));
    await waitFor(() => {
      expect(navigator.clipboard.writeText).toHaveBeenCalledWith(
        'Hi Maya, Thursday at 3 PM works great!',
      );
    });

    // Regenerate & Alternative angle
    fireEvent.click(screen.getByRole('button', { name: /Generate alternative/i }));
    await waitFor(() => {
      expect(aiSmartReplyService.generateReplies).toHaveBeenCalledTimes(2);
      expect(aiSmartReplyService.generateReplies.mock.calls[1][0]).toEqual(
        expect.objectContaining({ alternative_angle: expect.any(String) }),
      );
    });
  });

  it('Email Summarizer page: selects format & length, displays structured insights & action items, copies summary & action items, and regenerates', async () => {
    aiSummarizationService.summarizeEmail.mockResolvedValue(SUMMARY_RESPONSE);

    renderWithProviders(<EmailSummarizerPage />, { route: '/app/ai/summarize' });
    expect(screen.getByRole('heading', { name: 'Email Summarizer' })).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Email content to summarize/i), {
      target: {
        value:
          'Team, our product launch is set for July 8. Priya Sharma needs to share the final QA sign-off report by July 5. Please also confirm customer release email copy.',
      },
    });
    fireEvent.click(screen.getByRole('radio', { name: /Executive Summary/i }));
    const lengthGroup = screen.getByRole('radiogroup', { name: /Summary length/i });
    fireEvent.click(within(lengthGroup).getByRole('radio', { name: /^Short/i }));
    fireEvent.click(screen.getByRole('button', { name: /Summarize Email/i }));

    await waitFor(() => {
      expect(aiSummarizationService.summarizeEmail).toHaveBeenCalledWith(
        expect.objectContaining({
          summary_format: 'executive',
          summary_length: 'short',
        }),
        expect.any(Object),
      );
    });

    expect(screen.getByTestId('summary-result')).toBeInTheDocument();
    expect(screen.getByTestId('summary-result')).toHaveTextContent('July 8');
    expect(screen.getByTestId('summary-action-items')).toHaveTextContent(
      'Share final QA sign-off report',
    );
    expect(screen.getByTestId('summary-action-items')).toHaveTextContent('Owner: Priya Sharma');
    expect(screen.getByTestId('summary-action-items')).toHaveTextContent('Due: July 5');

    // Copy Summary & Copy Action Items
    fireEvent.click(screen.getByRole('button', { name: /Copy Summary/i }));
    await waitFor(() => {
      expect(navigator.clipboard.writeText).toHaveBeenCalledWith(
        expect.stringContaining('The product launch is scheduled for July 8'),
      );
    });

    fireEvent.click(screen.getByRole('button', { name: /Copy Action Items/i }));
    await waitFor(() => {
      expect(navigator.clipboard.writeText).toHaveBeenCalledWith(
        expect.stringContaining('Share final QA sign-off report (Owner: Priya Sharma | Due: July 5 | Status: In progress)'),
      );
    });

    // Regenerate
    fireEvent.click(screen.getByRole('button', { name: /Regenerate Summary/i }));
    await waitFor(() => {
      expect(aiSummarizationService.summarizeEmail).toHaveBeenCalledTimes(2);
    });
  });

  it('Email Translator page: supports auto-detect, 20 languages, swap, side-by-side RTL comparison, copy & error recovery', async () => {
    aiTranslationService.translateEmail
      .mockRejectedValueOnce({
        status: 504,
        message: 'Translation timed out. Please retry.',
      })
      .mockResolvedValueOnce(TRANSLATION_RESPONSE);

    renderWithProviders(<EmailTranslatorPage />, { route: '/app/ai/translate' });
    expect(screen.getByRole('heading', { name: 'Email Translator' })).toBeInTheDocument();

    const sourceSelect = screen.getByLabelText(/Source language/i);
    const targetSelect = screen.getByLabelText(/Target language/i);
    const swapBtn = screen.getByRole('button', { name: /Swap languages/i });

    // Swap is disabled while source is Auto-detect
    expect(sourceSelect).toHaveValue('auto');
    expect(swapBtn).toBeDisabled();

    // Explicit source enables swap
    fireEvent.change(sourceSelect, { target: { value: 'en' } });
    fireEvent.change(targetSelect, { target: { value: 'ar' } });
    expect(swapBtn).not.toBeDisabled();
    fireEvent.click(swapBtn);
    expect(sourceSelect).toHaveValue('ar');
    expect(targetSelect).toHaveValue('en');

    // Switch back to Auto-detect -> Arabic for test
    fireEvent.change(sourceSelect, { target: { value: 'auto' } });
    fireEvent.change(targetSelect, { target: { value: 'ar' } });

    const sourceInput = screen.getByLabelText(/Source email content/i);
    fireEvent.change(sourceInput, {
      target: { value: 'Hi Priya, invoice #4421 ($1,250) is due May 10.' },
    });

    // First attempt errors and preserves user input
    fireEvent.click(screen.getByRole('button', { name: /Translate Email/i }));
    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Translation timed out');
    });
    expect(sourceInput).toHaveValue('Hi Priya, invoice #4421 ($1,250) is due May 10.');

    // Retry succeeds and renders responsive side-by-side RTL comparison
    fireEvent.click(screen.getByRole('button', { name: /Try again/i }));
    await waitFor(() => {
      expect(screen.getByTestId('translation-comparison')).toBeInTheDocument();
    });

    const translatedPane = screen.getByTestId('translation-output-panel');
    expect(translatedPane).toHaveAttribute('dir', 'rtl');
    expect(translatedPane).toHaveTextContent('#4421');
    const grid = screen.getByTestId('translation-original-panel').closest('.grid');
    expect(grid.className).toContain('grid-cols-1');
    expect(grid.className).toContain('lg:grid-cols-2');

    fireEvent.click(screen.getByRole('button', { name: /Copy Translation/i }));
    await waitFor(() => {
      expect(navigator.clipboard.writeText).toHaveBeenCalledWith(
        TRANSLATION_RESPONSE.data.translated_text,
      );
    });
  });

  it('Subject Generator page: generates 3-5 suggestions from body alone, copies, and regenerates', async () => {
    aiSubjectService.generateSubjects.mockResolvedValue(SUBJECT_RESPONSE);

    renderWithProviders(<SubjectGeneratorPage />, { route: '/app/ai/subject-generator' });
    expect(screen.getByRole('heading', { name: 'Subject Generator' })).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Email body/i), {
      target: {
        value: 'Hi Maya, confirming our Q3 roadmap review on Thursday at 3 PM to align on release priorities.',
      },
    });
    fireEvent.click(screen.getByRole('button', { name: /Generate Subjects/i }));

    await waitFor(() => {
      expect(aiSubjectService.generateSubjects).toHaveBeenCalledWith(
        expect.objectContaining({
          email_body: expect.stringContaining('Q3 roadmap review'),
          suggestion_count: 4,
        }),
        expect.any(Object),
      );
    });

    expect(screen.getByTestId('subject-suggestions')).toBeInTheDocument();
    expect(screen.getByTestId('subject-option-0')).toHaveTextContent(
      'Q3 Roadmap Review — Thursday 3 PM Confirmation',
    );
    expect(screen.getByTestId('subject-option-3')).toHaveTextContent(
      'Q3 Roadmap Priorities & Release Schedule Review',
    );

    // Copy individual suggestion
    const firstItem = screen.getByTestId('subject-option-0');
    fireEvent.click(within(firstItem).getByRole('button', { name: /^Copy$/i }));
    await waitFor(() => {
      expect(navigator.clipboard.writeText).toHaveBeenCalledWith(
        'Q3 Roadmap Review — Thursday 3 PM Confirmation',
      );
    });

    // Generate more
    fireEvent.click(screen.getByRole('button', { name: /Generate more/i }));
    await waitFor(() => {
      expect(aiSubjectService.generateSubjects).toHaveBeenCalledTimes(2);
    });
  });

  it('ComposeEmail integration: confirms before replacing body/subject, preserves subject on body changes, preserves body on subject change, and autosaves existing draftId', async () => {
    aiSubjectService.generateSubjects.mockResolvedValue(SUBJECT_RESPONSE);
    aiTranslationService.translateEmail.mockResolvedValue(TRANSLATION_RESPONSE);
    aiSmartReplyService.generateReplies.mockResolvedValue(SMART_REPLY_RESPONSE);

    const existingDraft = {
      id: 'draft-existing-p12',
      from_email: 'avery@mailgenius.dev',
      to_recipients: ['maya@company.com'],
      cc_recipients: [],
      bcc_recipients: [],
      subject: 'Original Subject Line',
      body_html: '<p>Original draft body content for Q3 roadmap review.</p>',
      body_text: 'Original draft body content for Q3 roadmap review.',
      status: 'draft',
      attachments: [],
    };

    renderWithProviders(
      <Routes>
        <Route path="/app/compose" element={<ComposeEmail initialDraft={existingDraft} />} />
      </Routes>,
      { route: '/app/compose' },
    );

    const subjectInput = screen.getByLabelText(/^Subject$/i);
    expect(subjectInput).toHaveValue('Original Subject Line');

    // 1. Generate Subject inside Compose -> requires explicit confirmation before replacing existing subject, never modifies body
    fireEvent.click(screen.getByRole('button', { name: /Generate Subject/i }));
    const subjectDialog = screen.getByRole('dialog');
    fireEvent.click(within(subjectDialog).getByRole('button', { name: /Generate Subjects/i }));

    await waitFor(() => {
      expect(within(subjectDialog).getByTestId('subject-option-0')).toBeInTheDocument();
    });

    fireEvent.click(
      within(within(subjectDialog).getByTestId('subject-option-0')).getByRole('button', {
        name: /Replace Subject/i,
      }),
    );

    // Explicit replace confirmation dialog appears
    expect(screen.getByText(/Replace existing subject line\?/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Replace subject' }));

    await waitFor(() => {
      expect(subjectInput).toHaveValue('Q3 Roadmap Review — Thursday 3 PM Confirmation');
    });

    // Save draft verifies existing draftId is updated (never duplicated) and body is untouched
    fireEvent.click(screen.getByRole('button', { name: /Save Draft/i }));
    await waitFor(() => {
      expect(emailService.updateDraft).toHaveBeenCalledWith(
        'draft-existing-p12',
        expect.objectContaining({
          subject: 'Q3 Roadmap Review — Thursday 3 PM Confirmation',
          body_html: expect.stringContaining('Original draft body content'),
        }),
      );
    });
    expect(emailService.createDraft).not.toHaveBeenCalled();

    // 2. Smart Reply replace inside Compose -> confirms before replacing existing body & preserves updated subject
    fireEvent.click(screen.getByRole('button', { name: /^Smart Reply$/i }));
    const srDialog = screen.getByRole('dialog');
    fireEvent.change(within(srDialog).getByLabelText(/Original email to reply to/i), {
      target: { value: 'Hi Avery, can we meet Thursday at 3 PM?' },
    });
    fireEvent.click(within(srDialog).getByRole('button', { name: /Generate Smart Reply/i }));

    await waitFor(() => {
      expect(within(srDialog).getByTestId('smart-reply-card-0')).toBeInTheDocument();
    });

    fireEvent.click(
      within(within(srDialog).getByTestId('smart-reply-card-0')).getByRole('button', {
        name: /Replace Draft Body/i,
      }),
    );
    expect(screen.getByText(/Replace existing email body\?/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Replace body' }));

    // Subject line preserved after body replacement
    await waitFor(() => {
      expect(subjectInput).toHaveValue('Q3 Roadmap Review — Thursday 3 PM Confirmation');
    });
    fireEvent.click(screen.getByRole('button', { name: /Save Draft/i }));
    await waitFor(() => {
      const lastCall =
        emailService.updateDraft.mock.calls[emailService.updateDraft.mock.calls.length - 1];
      expect(lastCall[0]).toBe('draft-existing-p12');
      expect(lastCall[1].subject).toBe('Q3 Roadmap Review — Thursday 3 PM Confirmation');
      expect(lastCall[1].body_html).toContain('Thursday at 3 PM works well for me');
    });
  });
});
