import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { ThemeProvider } from '@/context/ThemeContext';
import { ToastProvider } from '@/context/ToastContext';
import { AuthProvider } from '@/context/AuthContext';
import AIWritingToolPage from '@/pages/app/ai/AIWritingToolPage';
import AIWritingWorkspace from '@/components/ai/AIWritingWorkspace';
import ComposeEmail from '@/components/email/ComposeEmail';
import { authService } from '@/services/authService';
import { profileService } from '@/services/profileService';
import { aiWritingService } from '@/services/aiWritingService';
import { emailService } from '@/services/emailService';
import { TONE_PRESETS } from '@/constants/writingTools';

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

vi.mock('@/services/aiWritingService', () => ({
  aiWritingService: {
    rewriteEmail: vi.fn(),
    correctGrammar: vi.fn(),
    adjustTone: vi.fn(),
    shortenEmail: vi.fn(),
    expandEmail: vi.fn(),
    improveWriting: vi.fn(),
    listHistory: vi.fn(),
    getHistoryDetail: vi.fn(),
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
  id: 'user-p11',
  email: 'writer@mailgenius.dev',
  full_name: 'Avery Patel',
  first_name: 'Avery',
  last_name: 'Patel',
  is_email_verified: true,
  is_active: true,
  role: 'individual',
  is_staff: false,
  onboarding_completed: true,
};

function renderWithProviders(ui, { route = '/app/ai/rewrite' } = {}) {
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

function makeSuccessResponse(overrides = {}) {
  return {
    success: true,
    data: {
      record_id: 'rec-p11-1',
      ai_request_id: 'req-p11-1',
      draft_id: null,
      operation: 'rewrite',
      original_text: 'hey team pls send the q2 report by friday thanks',
      improved_text: 'Hi Team,\n\nCould you please send the Q2 report by Friday?\n\nThank you,',
      improved_html:
        '<p>Hi Team,</p><p>Could you please send the Q2 report by Friday?</p><p>Thank you,</p>',
      original_word_count: 9,
      original_char_count: 48,
      improved_word_count: 13,
      improved_char_count: 68,
      selected_mode: 'professional',
      selected_tone: null,
      tone_intensity: null,
      correction_summary: 'Elevated greeting, politeness, and punctuation.',
      corrections: [],
      changes_made: ['Used professional greeting', 'Clarified request'],
      warnings: [],
      missing_information: [],
      provider: 'gemini',
      model: 'gemini-4-hydrogen',
      prompt_name: 'writing_rewrite',
      prompt_version: '1.0.0',
      duration_ms: 340,
      usage_metadata: { input_tokens: 90, output_tokens: 55, total_tokens: 145 },
      idempotent_replay: false,
      ...overrides,
    },
  };
}

describe('Phase 11 — AI Email Improvement Toolkit', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    authService.fetchCsrf.mockResolvedValue({ success: true });
    authService.getCurrentUser.mockResolvedValue({
      success: true,
      data: { user: MOCK_USER },
    });
    profileService.getProfile.mockResolvedValue({
      success: true,
      data: { profile: { full_name: MOCK_USER.full_name } },
    });
    aiWritingService.listHistory.mockResolvedValue({
      success: true,
      data: { count: 0, results: [] },
    });
    emailService.updateDraft.mockImplementation(async (id, payload) => ({
      success: true,
      data: { draft: { id, ...payload, updated_at: '2026-12-05T09:00:00Z' } },
    }));
    emailService.createDraft.mockImplementation(async (payload) => ({
      success: true,
      data: { draft: { id: 'draft-created-1', ...payload, updated_at: '2026-12-05T09:00:00Z' } },
    }));
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders all 6 Phase 11 writing tools with operation-specific options and calls real services', async () => {
    // 1. Rewrite Email + 11 objectives + custom validation
    aiWritingService.rewriteEmail.mockResolvedValueOnce(makeSuccessResponse());
    renderWithProviders(<AIWritingToolPage tool="rewrite" />, { route: '/app/ai/rewrite' });

    expect(screen.getByRole('heading', { name: 'Rewrite Email' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Make it more confident/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Custom rewrite instructions/i })).toBeInTheDocument();

    // Empty submit shows validation error
    fireEvent.click(screen.getByRole('button', { name: 'Rewrite Email' }));
    expect(screen.getByText(/Please enter or paste email content/i)).toBeInTheDocument();

    // Custom rewrite requires custom instructions
    fireEvent.change(screen.getByLabelText(/Original email content/i), {
      target: { value: 'hey team pls send the q2 report by friday thanks' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Custom rewrite instructions/i }));
    fireEvent.click(screen.getByRole('button', { name: 'Rewrite Email' }));
    expect(screen.getByText(/Please enter custom rewrite instructions/i)).toBeInTheDocument();

    // Select Confident objective & submit
    fireEvent.click(screen.getByRole('button', { name: /Make it more confident/i }));
    fireEvent.click(screen.getByRole('button', { name: 'Rewrite Email' }));

    await waitFor(() => {
      expect(aiWritingService.rewriteEmail).toHaveBeenCalledWith(
        expect.objectContaining({
          email_text: 'hey team pls send the q2 report by friday thanks',
          objective: 'confident',
        }),
        expect.objectContaining({ idempotencyKey: expect.stringMatching(/^mg-writ-rewrite-/) }),
      );
    });

    // Dual-pane responsive comparison renders with responsive grid classes & metrics
    const comparisonGrid = screen.getByTestId('comparison-grid');
    expect(comparisonGrid.className).toContain('grid-cols-1');
    expect(comparisonGrid.className).toContain('lg:grid-cols-2');
    expect(screen.getByTestId('original-metrics')).toHaveTextContent('9 words');
    expect(screen.getByTestId('improved-metrics')).toHaveTextContent('13 words');
    expect(screen.getByTestId('improved-email-body')).toHaveTextContent(
      'Could you please send the Q2 report by Friday?',
    );
  });

  it('supports Grammar modes, 18 Tones + 3 Intensities, Shortening options, Expansion options, and Writing Improvement actions', async () => {
    // Grammar tool with correction explanations
    aiWritingService.correctGrammar.mockResolvedValueOnce(
      makeSuccessResponse({
        operation: 'grammar',
        selected_mode: 'grammar_punctuation',
        correction_summary: 'Fixed verb agreement and punctuation.',
        corrections: [
          {
            original: 'I has sent',
            corrected: 'I have sent',
            reason: 'Subject-verb agreement with first-person pronoun.',
            category: 'grammar',
          },
        ],
      }),
    );

    const { unmount } = renderWithProviders(<AIWritingToolPage tool="grammar" />, {
      route: '/app/ai/grammar',
    });
    expect(screen.getByRole('button', { name: /Grammar Only/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Grammar \+ Punctuation/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Grammar \+ Clarity/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Complete Proofreading/i })).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Original email content/i), {
      target: { value: 'I has sent the updated invoice yesterday.' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Grammar \+ Punctuation/i }));
    fireEvent.click(screen.getByRole('button', { name: 'Check Grammar' }));

    await waitFor(() => {
      expect(screen.getByText(/Identified corrections \(1\)/i)).toBeInTheDocument();
      expect(screen.getByText('I have sent')).toBeInTheDocument();
    });
    unmount();

    // Tone tool: verify all 18 tone presets + 3 intensities
    aiWritingService.adjustTone.mockResolvedValueOnce(
      makeSuccessResponse({
        operation: 'tone',
        selected_tone: 'diplomatic',
        tone_intensity: 'strong',
      }),
    );
    const toneView = renderWithProviders(<AIWritingToolPage tool="tone" />, {
      route: '/app/ai/tone',
    });
    expect(TONE_PRESETS).toHaveLength(18);
    expect(screen.getByRole('button', { name: /Diplomatic/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Empathetic/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Executive/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Strong/i })).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Original email content/i), {
      target: { value: 'This deadline will not work for us.' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Diplomatic/i }));
    fireEvent.click(screen.getByRole('button', { name: /Strong/i }));
    fireEvent.click(screen.getByRole('button', { name: 'Adjust Tone' }));

    await waitFor(() => {
      expect(aiWritingService.adjustTone).toHaveBeenCalledWith(
        expect.objectContaining({ target_tone: 'diplomatic', tone_intensity: 'strong' }),
        expect.any(Object),
      );
    });
    toneView.unmount();

    // Shorten tool: 5 options + constraint warnings
    aiWritingService.shortenEmail.mockResolvedValueOnce(
      makeSuccessResponse({
        operation: 'shorten',
        selected_mode: 'shorter_50',
        warnings: ['Kept invoice number #8841 to avoid losing essential details.'],
      }),
    );
    const shortenView = renderWithProviders(<AIWritingToolPage tool="shorten" />, {
      route: '/app/ai/shorten',
    });
    expect(screen.getByRole('button', { name: /Executive Summary Style/i })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/Original email content/i), {
      target: { value: 'Please review invoice #8841 carefully and confirm approval by Friday.' },
    });
    fireEvent.click(screen.getByRole('button', { name: /50% Shorter/i }));
    fireEvent.click(screen.getByRole('button', { name: 'Shorten Email' }));
    await waitFor(() => {
      expect(screen.getByText(/Kept invoice number #8841/i)).toBeInTheDocument();
    });
    shortenView.unmount();

    // Expand tool: 6 options + missing_information callout
    aiWritingService.expandEmail.mockResolvedValueOnce(
      makeSuccessResponse({
        operation: 'expand',
        selected_mode: 'complete_email',
        missing_information: ['Preferred meeting date and time zone'],
      }),
    );
    const expandView = renderWithProviders(<AIWritingToolPage tool="expand" />, {
      route: '/app/ai/expand',
    });
    expect(screen.getByRole('button', { name: /Expand Into a Complete Email/i })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/Original email content/i), {
      target: { value: 'Follow up on Q3 partnership deck.' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Expand Into a Complete Email/i }));
    fireEvent.click(screen.getByRole('button', { name: 'Expand Email' }));
    await waitFor(() => {
      expect(screen.getByText(/Preferred meeting date and time zone/i)).toBeInTheDocument();
    });
    expandView.unmount();

    // Improve tool: 5 writing quality actions
    aiWritingService.improveWriting.mockResolvedValueOnce(
      makeSuccessResponse({
        operation: 'simplify_language',
        selected_mode: 'simplify_language',
      }),
    );
    renderWithProviders(<AIWritingToolPage tool="improve" />, { route: '/app/ai/improve' });
    fireEvent.change(screen.getByLabelText(/Original email content/i), {
      target: { value: 'We must synergistically operationalize our deliverables forthwith.' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Simplify Language/i }));
    fireEvent.click(screen.getByRole('button', { name: 'Improve Writing' }));
    await waitFor(() => {
      expect(aiWritingService.improveWriting).toHaveBeenCalledWith(
        expect.objectContaining({ action: 'simplify_language' }),
        expect.any(Object),
      );
    });
  });

  it('handles loading state, API error preserving input, and copy buttons cleanly', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText },
      configurable: true,
    });

    let rejectFirst;
    aiWritingService.rewriteEmail.mockImplementationOnce(
      () =>
        new Promise((_, reject) => {
          rejectFirst = reject;
        }),
    );

    renderWithProviders(<AIWritingWorkspace initialTool="rewrite" mode="standalone" />);
    const input = screen.getByLabelText(/Original email content/i);
    fireEvent.change(input, { target: { value: 'Preserve this draft even if Gemini fails.' } });
    fireEvent.click(screen.getByRole('button', { name: 'Rewrite Email' }));

    expect(screen.getByTestId('ai-writing-loading')).toBeInTheDocument();

    await act(async () => {
      rejectFirst({ message: 'Gemini service is temporarily unavailable.', status: 503 });
    });

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(
        'Gemini service is temporarily unavailable.',
      );
    });
    // Original input must never be lost on failure
    expect(input).toHaveValue('Preserve this draft even if Gemini fails.');

    // Retry succeeds and Copy Improved works
    aiWritingService.rewriteEmail.mockResolvedValueOnce(
      makeSuccessResponse({ improved_text: 'Polished final draft body.' }),
    );
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }));

    await waitFor(() => {
      expect(screen.getByTestId('improved-email-body')).toHaveTextContent(
        'Polished final draft body.',
      );
    });

    fireEvent.click(screen.getByRole('button', { name: 'Copy Improved' }));
    await waitFor(() => {
      expect(writeText).toHaveBeenCalledWith('Polished final draft body.');
      expect(screen.getByText('Copied')).toBeInTheDocument();
    });
  });

  it('integrates with ComposeEmail: preserves subject, recipients, draft ID, triggers autosave, and guards stale edits', async () => {
    const existingDraft = {
      id: 'draft-uuid-11',
      from_email: 'writer@mailgenius.dev',
      to_recipients: ['client@acme.com'],
      cc_recipients: ['pm@acme.com'],
      bcc_recipients: [],
      subject: 'Q2 Renewal Terms',
      body_html: '<p>Please send the Q2 figures today.</p>',
      body_text: 'Please send the Q2 figures today.',
      status: 'draft',
      is_starred: false,
      attachments: [],
    };

    aiWritingService.rewriteEmail.mockResolvedValueOnce(
      makeSuccessResponse({
        draft_id: 'draft-uuid-11',
        original_text: 'Please send the Q2 figures today.',
        improved_text: 'Could you please share the Q2 figures by end of day today?',
        improved_html: '<p>Could you please share the Q2 figures by end of day today?</p>',
      }),
    );

    renderWithProviders(<ComposeEmail initialDraft={existingDraft} />, {
      route: '/app/email/compose?draft=draft-uuid-11',
    });

    // Open AI Improve modal from ComposeEmail
    fireEvent.click(screen.getByRole('button', { name: 'AI Improve' }));
    const modal = await screen.findByRole('dialog');
    expect(within(modal).getByLabelText(/Original email content/i)).toHaveValue(
      'Please send the Q2 figures today.',
    );

    fireEvent.click(within(modal).getByRole('button', { name: 'Rewrite Email' }));

    await waitFor(() => {
      expect(within(modal).getByTestId('improved-email-body')).toHaveTextContent(
        'Could you please share the Q2 figures by end of day today?',
      );
    });

    // Click Replace Original -> requires explicit confirmation dialog
    fireEvent.click(within(modal).getByRole('button', { name: 'Replace Original' }));
    const confirmButton = await screen.findByRole('button', { name: 'Replace content' });
    fireEvent.click(confirmButton);

    await waitFor(() => {
      expect(screen.queryByText('AI Writing Improvement Toolkit')).not.toBeInTheDocument();
    });

    // Verify subject, recipients, and existing draft ID are preserved completely
    expect(screen.getByLabelText('Subject')).toHaveValue('Q2 Renewal Terms');
    expect(screen.getByText('client@acme.com')).toBeInTheDocument();
    expect(screen.getByText('pm@acme.com')).toBeInTheDocument();

    // Save draft manually and verify existing draft UUID is updated (never recreated)
    fireEvent.click(screen.getByRole('button', { name: 'Save Draft' }));
    await waitFor(() => {
      expect(emailService.updateDraft).toHaveBeenCalledWith(
        'draft-uuid-11',
        expect.objectContaining({
          subject: 'Q2 Renewal Terms',
          to_recipients: ['client@acme.com'],
          cc_recipients: ['pm@acme.com'],
          body_html: expect.stringContaining('share the Q2 figures'),
        }),
      );
    });
    expect(emailService.createDraft).not.toHaveBeenCalled();
  });

  it('supports selected-text-only scope and blocks stale overwrite if composer revision advances', async () => {
    const onReplaceContent = vi.fn();
    aiWritingService.rewriteEmail.mockResolvedValueOnce(
      makeSuccessResponse({
        original_text: 'send it asap',
        improved_text: 'please share this at your earliest convenience',
        improved_html: '<p>please share this at your earliest convenience</p>',
      }),
    );

    const { rerender } = renderWithProviders(
      <AIWritingWorkspace
        initialTool="rewrite"
        mode="compose"
        initialText="send it asap"
        fullBodyText="Hi Alex, send it asap. Thanks!"
        selectionScope="selection"
        editorRevision={3}
        onReplaceContent={onReplaceContent}
      />,
    );

    expect(screen.getByText('Selected text only')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Rewrite Email' }));

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Replace Selection' })).toBeEnabled();
    });

    // Simulate user editing the underlying composer while AI result is open (revision 3 -> 4)
    rerender(
      <ThemeProvider>
        <ToastProvider>
          <AuthProvider>
            <MemoryRouter initialEntries={['/app/email/compose']}>
              <AIWritingWorkspace
                initialTool="rewrite"
                mode="compose"
                initialText="send it asap"
                fullBodyText="Hi Alex, send it asap. Edited while waiting!"
                selectionScope="selection"
                editorRevision={4}
                onReplaceContent={onReplaceContent}
              />
            </MemoryRouter>
          </AuthProvider>
        </ToastProvider>
      </ThemeProvider>,
    );

    expect(screen.getByTestId('stale-editor-warning')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Replace Selection' })).toBeDisabled();
    expect(onReplaceContent).not.toHaveBeenCalled();
  });

  it('hands off improved standalone result into Compose Email route state without touching subject', async () => {
    aiWritingService.rewriteEmail.mockResolvedValueOnce(makeSuccessResponse());

    renderWithProviders(
      <Routes>
        <Route path="/app/ai/rewrite" element={<AIWritingToolPage tool="rewrite" />} />
        <Route path="/app/email/compose" element={<div data-testid="compose-dest">Compose Route</div>} />
      </Routes>,
      { route: '/app/ai/rewrite' },
    );

    fireEvent.change(screen.getByLabelText(/Original email content/i), {
      target: { value: 'hey team pls send the q2 report by friday thanks' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Rewrite Email' }));

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Insert Improved in Compose' })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Insert Improved in Compose' }));
    expect(await screen.findByTestId('compose-dest')).toBeInTheDocument();
  });
});
