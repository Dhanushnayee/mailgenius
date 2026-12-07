import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '@/context/AuthContext';
import { ThemeProvider } from '@/context/ThemeContext';
import { ToastProvider } from '@/context/ToastContext';
import ComposeEmail from '@/components/email/ComposeEmail';
import AIEmailGeneratorPage from '@/pages/app/ai/AIEmailGeneratorPage';
import { authService } from '@/services/authService';
import { profileService } from '@/services/profileService';
import { emailService } from '@/services/emailService';
import { aiEmailService } from '@/services/aiEmailService';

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

vi.mock('@/services/emailService', () => {
  const mockEmailService = {
    createDraft: vi.fn(),
    updateDraft: vi.fn(),
    deleteDraft: vi.fn(),
    getDraft: vi.fn(),
    listDrafts: vi.fn(),
    uploadAttachment: vi.fn(),
    deleteAttachment: vi.fn(),
  };
  return {
    emailService: mockEmailService,
    default: mockEmailService,
  };
});

vi.mock('@/services/aiEmailService', () => {
  const mockAiEmailService = {
    generateEmail: vi.fn(),
    regenerateEmail: vi.fn(),
    listGenerationHistory: vi.fn(),
    getGenerationHistoryDetail: vi.fn(),
  };
  return {
    aiEmailService: mockAiEmailService,
    default: mockAiEmailService,
  };
});

const TEST_USER = {
  id: 'user-p10-1',
  full_name: 'Alex Rivera',
  first_name: 'Alex',
  last_name: 'Rivera',
  email: 'alex@mailgenius.ai',
  is_email_verified: true,
  is_active: true,
  role: 'individual',
  is_staff: false,
  onboarding_completed: true,
};

function renderWithProviders(ui, { initialEntries = ['/app/ai/generate'] } = {}) {
  return render(
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>,
  );
}

const SINGLE_GENERATION_RESPONSE = {
  success: true,
  message: 'Email content generated successfully.',
  data: {
    generation_id: 'gen-uuid-1001',
    ai_request_id: 'aireq-1001',
    draft_id: null,
    parent_record_id: null,
    is_regeneration: false,
    category: 'meeting_request',
    category_group: 'professional',
    category_label: 'Meeting Request',
    communication_style: 'professional',
    provider: 'gemini',
    model: 'gemini-4-hydrogen',
    prompt_name: 'email_generation_single',
    prompt_version: '1.0.0',
    duration_ms: 420,
    usage: { input_tokens: 130, output_tokens: 92, total_tokens: 222 },
    idempotent_replay: false,
    variations: [
      {
        index: 0,
        label: 'Option 1',
        body_text:
          'Hi Jordan,\n\nWould you have 20 minutes next Tuesday to align on the Q3 launch milestones?\n\nBest,\nAlex Rivera',
        body_html:
          '<p>Hi Jordan,</p><p>Would you have 20 minutes next Tuesday to align on the Q3 launch milestones?</p><p>Best,<br>Alex Rivera</p>',
        word_count: 18,
        char_count: 109,
        generation_notes: 'Concise professional meeting request preserving supplied facts.',
        missing_information: ['Preferred time zone or exact time window'],
        used_personalization: ['sender_name', 'recipient_name'],
      },
    ],
  },
};

const MULTI_VARIATION_RESPONSE = {
  success: true,
  data: {
    ...SINGLE_GENERATION_RESPONSE.data,
    generation_id: 'gen-uuid-1002',
    prompt_name: 'email_generation_variations',
    variations: [
      {
        index: 0,
        label: 'Option 1 — Direct',
        body_text: 'Hi Jordan,\n\nCan we meet Tuesday at 10 AM to finalize Q3 milestones?\n\nBest,\nAlex',
        body_html:
          '<p>Hi Jordan,</p><p>Can we meet Tuesday at 10 AM to finalize Q3 milestones?</p><p>Best,<br>Alex</p>',
        word_count: 14,
        char_count: 82,
        generation_notes: 'Direct scheduling structure.',
        missing_information: [],
        used_personalization: ['sender_name', 'recipient_name'],
      },
      {
        index: 1,
        label: 'Option 2 — Detailed',
        body_text:
          'Hello Jordan,\n\nI would love to schedule a brief meeting Tuesday at 10 AM so we can confirm our Q3 roadmap.\n\nWarm regards,\nAlex',
        body_html:
          '<p>Hello Jordan,</p><p>I would love to schedule a brief meeting Tuesday at 10 AM so we can confirm our Q3 roadmap.</p><p>Warm regards,<br>Alex</p>',
        word_count: 22,
        char_count: 127,
        generation_notes: 'Warmer expanded framing.',
        missing_information: ['Meeting link'],
        used_personalization: ['sender_name', 'recipient_name'],
      },
    ],
  },
};

describe('Phase 10 — Advanced AI Email Generation & Personalization', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    authService.getCurrentUser.mockResolvedValue({
      success: true,
      data: { user: TEST_USER },
    });
    profileService.getProfile.mockResolvedValue({
      success: true,
      data: {
        profile: {
          full_name: 'Alex Rivera',
          job_title: 'Product Lead',
          company: 'Northstar Labs',
        },
      },
    });
    aiEmailService.listGenerationHistory.mockResolvedValue({
      success: true,
      data: {
        count: 1,
        results: [
          {
            id: 'hist-1',
            category: 'meeting_request',
            category_group: 'professional',
            communication_style: 'professional',
            variation_count: 1,
            is_regeneration: false,
            prompt_name: 'email_generation_single',
            prompt_version: '1.0.0',
            model: 'gemini-4-hydrogen',
            purpose_summary: 'Schedule Q3 launch alignment',
            personalization_fields_used: ['sender_name', 'recipient_name'],
            total_token_count: 222,
            request_duration_ms: 420,
            created_at: '2026-04-01T12:00:00Z',
          },
        ],
      },
    });
    emailService.updateDraft.mockResolvedValue({
      success: true,
      data: {
        draft: {
          id: 'draft-existing-77',
          from_email: 'alex@mailgenius.ai',
          subject: 'Existing Q3 Subject',
          body_html: '<p>Updated</p>',
          body_text: 'Updated',
          updated_at: '2026-04-01T12:05:00Z',
        },
      },
    });
    emailService.createDraft.mockResolvedValue({
      success: true,
      data: {
        draft: {
          id: 'draft-created-99',
          from_email: 'alex@mailgenius.ai',
          subject: '',
          body_html: '<p>Generated</p>',
          body_text: 'Generated',
          updated_at: '2026-04-01T12:05:00Z',
        },
      },
    });
  });

  it('validates empty submissions and allows natural-language-only generation with preview, personalization badges, missing info warnings, and copy', async () => {
    const user = userEvent.setup();
    const writeTextMock = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText: writeTextMock },
      configurable: true,
    });
    aiEmailService.generateEmail.mockResolvedValue(SINGLE_GENERATION_RESPONSE);

    renderWithProviders(<AIEmailGeneratorPage />);

    // Wait for page mount
    expect(await screen.findByRole('heading', { name: 'AI Email Generator' })).toBeInTheDocument();

    // Empty submission shows validation error without calling API
    await user.click(screen.getByRole('button', { name: /Generate Email/i }));
    expect(
      await screen.findByText(/Describe what this email should accomplish/i),
    ).toBeInTheDocument();
    expect(aiEmailService.generateEmail).not.toHaveBeenCalled();

    // Enter simple natural-language instruction only (no optional fields required)
    await user.type(
      screen.getByLabelText(/What should this email accomplish/i),
      'Ask Jordan for a 20-minute Q3 alignment call next Tuesday.',
    );
    await user.click(screen.getByRole('button', { name: /Generate Email/i }));

    // Preview renders body, personalization badges, and missing information warning
    expect(await screen.findByTestId('generation-preview')).toBeInTheDocument();
    expect(screen.getByTestId('generated-body-text')).toHaveTextContent(
      /20 minutes next Tuesday/i,
    );
    expect(screen.getByText('Sender Name')).toBeInTheDocument();
    expect(screen.getByText('Recipient Name')).toBeInTheDocument();
    expect(screen.getByText(/Preferred time zone or exact time window/i)).toBeInTheDocument();

    // Copy action writes plain text body to clipboard
    await user.click(screen.getByRole('button', { name: /Copy content/i }));
    expect(writeTextMock).toHaveBeenCalledWith(
      SINGLE_GENERATION_RESPONSE.data.variations[0].body_text,
    );
  });

  it('supports category selection, explicit opt-in profile personalization, field removal, and live Gemini payload preview', async () => {
    const user = userEvent.setup();
    renderWithProviders(<AIEmailGeneratorPage />);

    expect(await screen.findByRole('heading', { name: 'AI Email Generator' })).toBeInTheDocument();

    // Switch category group to Professional and select Meeting Request
    await user.click(screen.getByRole('tab', { name: 'Professional' }));
    await user.click(screen.getByRole('button', { name: /Meeting Request/i }));

    // Opt in to Phase 6 profile name and organization explicitly
    const nameCheckbox = await screen.findByLabelText(/Name \(Alex Rivera\)/i);
    await user.click(nameCheckbox);
    expect(screen.getByLabelText(/Sender name/i)).toHaveValue('Alex Rivera');

    // Open exact payload preview sent to Gemini
    await user.click(screen.getByRole('button', { name: /Preview data sent to Gemini/i }));
    const payloadPreview = await screen.findByTestId('gemini-payload-preview');
    expect(payloadPreview).toHaveTextContent('"category": "meeting_request"');
    expect(payloadPreview).toHaveTextContent('"sender_name": "Alex Rivera"');
    expect(payloadPreview).not.toHaveTextContent('"password"');

    // Remove sender name field explicitly and verify payload preview updates
    await user.click(screen.getByRole('button', { name: 'Remove' }));
    expect(screen.getByTestId('gemini-payload-preview')).not.toHaveTextContent('Alex Rivera');
  });

  it('handles loading state, API error feedback, multi-variation comparison, and generation history tab', async () => {
    const user = userEvent.setup();
    let resolvePending;
    aiEmailService.generateEmail.mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolvePending = resolve;
        }),
    );

    renderWithProviders(<AIEmailGeneratorPage />);
    expect(await screen.findByRole('heading', { name: 'AI Email Generator' })).toBeInTheDocument();

    await user.type(
      screen.getByLabelText(/What should this email accomplish/i),
      'Schedule a Tuesday 10 AM sync with Jordan.',
    );
    await user.click(screen.getByRole('radio', { name: /2 options/i }));
    await user.click(screen.getByRole('button', { name: /Generate Email/i }));

    // Loading indicator shown while waiting on Gemini
    expect(await screen.findByText(/Generating 2 personalized variations/i)).toBeInTheDocument();

    // Resolve with 2 variations
    resolvePending(MULTI_VARIATION_RESPONSE);
    expect(await screen.findByText(/Compare generated variations \(2\)/i)).toBeInTheDocument();
    expect(screen.getByTestId('generated-body-text')).toHaveTextContent(/Can we meet Tuesday/i);

    // Switch to Option 2 explicitly
    await user.click(screen.getByRole('button', { name: /Option 2 — Detailed/i }));
    expect(screen.getByTestId('generated-body-text')).toHaveTextContent(
      /confirm our Q3 roadmap/i,
    );

    // Trigger regeneration error and confirm clean error banner
    aiEmailService.regenerateEmail.mockRejectedValueOnce({
      message: 'Daily AI generation quota exceeded. Please try again tomorrow.',
    });
    await user.click(screen.getByRole('button', { name: /^Regenerate$/i }));
    expect(
      await screen.findByText(/Daily AI generation quota exceeded/i),
    ).toBeInTheDocument();

    // Switch to Generation History tab and confirm user-scoped metadata loads
    await user.click(screen.getByRole('tab', { name: /Generation History/i }));
    expect(await screen.findByText('Schedule Q3 launch alignment')).toBeInTheDocument();
  });

  it('opens inside ComposeEmail, confirms before replacing existing content, preserves subject & existing draft UUID, and supports Insert at cursor', async () => {
    const user = userEvent.setup();
    aiEmailService.generateEmail.mockResolvedValue(SINGLE_GENERATION_RESPONSE);

    const existingDraft = {
      id: 'draft-existing-77',
      from_email: 'alex@mailgenius.ai',
      to_recipients: ['jordan@acme.com'],
      cc_recipients: [],
      bcc_recipients: [],
      subject: 'Existing Q3 Subject',
      body_html: '<p>My existing opening note.</p>',
      body_text: 'My existing opening note.',
      status: 'draft',
      is_starred: false,
      attachments: [],
    };

    renderWithProviders(
      <Routes>
        <Route path="*" element={<ComposeEmail initialDraft={existingDraft} />} />
      </Routes>,
      { initialEntries: ['/app/email/compose'] },
    );

    // Open AI Generator from ComposeEmail action bar
    const aiGenBtn = await screen.findByRole('button', { name: /AI Generate/i });
    await user.click(aiGenBtn);

    // Generate draft inside composer modal
    await user.type(
      screen.getByLabelText(/What should this email accomplish/i),
      'Propose a Q3 rollout meeting next Tuesday.',
    );
    await user.click(screen.getByRole('button', { name: /Generate Email/i }));
    expect(await screen.findByTestId('generation-preview')).toBeInTheDocument();

    // Click Replace content -> must open confirmation dialog because composer already has text
    await user.click(screen.getByRole('button', { name: /Replace content/i }));
    expect(await screen.findByText(/Replace existing email body\?/i)).toBeInTheDocument();

    // Confirm replacement
    await user.click(screen.getByRole('button', { name: /Replace body/i }));

    // Verify subject line was NOT overwritten and existing draft UUID is updated (not duplicated!)
    await waitFor(() => {
      expect(screen.getByDisplayValue('Existing Q3 Subject')).toBeInTheDocument();
    });

    // Save draft manually and confirm updateDraft was called with existing UUID (never createDraft)
    await user.click(screen.getByRole('button', { name: /Save Draft/i }));
    await waitFor(() => {
      expect(emailService.updateDraft).toHaveBeenCalledWith(
        'draft-existing-77',
        expect.objectContaining({
          subject: 'Existing Q3 Subject',
        }),
      );
    });
    expect(emailService.createDraft).not.toHaveBeenCalled();

    // Re-open AI Generate and verify Insert at cursor keeps existing content alongside new content
    await user.click(screen.getByRole('button', { name: /AI Generate/i }));
    await user.type(
      screen.getByLabelText(/What should this email accomplish/i),
      'Add a short closing follow-up.',
    );
    await user.click(screen.getByRole('button', { name: /Generate Email/i }));
    expect(await screen.findByTestId('generation-preview')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Insert at cursor/i }));

    await waitFor(() => {
      expect(screen.queryByTestId('generation-preview')).not.toBeInTheDocument();
    });
    expect(screen.getByDisplayValue('Existing Q3 Subject')).toBeInTheDocument();
  });
});
