import { describe, expect, it, vi, beforeEach } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { ToastProvider } from '@/context/ToastContext';
import { AuthContext } from '@/context/contexts';
import TemplateLibrary from '@/components/templates/TemplateLibrary';
import TemplatePreview from '@/components/templates/TemplatePreview';
import VersionHistory from '@/components/versions/VersionHistory';
import EmailHistoryPage from '@/pages/app/email/EmailHistoryPage';
import AdvancedSearchPage from '@/pages/app/search/AdvancedSearchPage';
import ComposeEmail from '@/components/email/ComposeEmail';
import {
  detectTemplateVariables,
  substitutePlainTextPreview,
} from '@/constants/phase13Management';

vi.mock('@/services/emailTemplateService', () => ({
  listTemplates: vi.fn(),
  getTemplateCategories: vi.fn(),
  getTemplate: vi.fn(),
  createTemplate: vi.fn(),
  updateTemplate: vi.fn(),
  deleteTemplate: vi.fn(),
  duplicateTemplate: vi.fn(),
  previewTemplate: vi.fn(),
  toggleTemplateFavorite: vi.fn(),
  toggleTemplateArchive: vi.fn(),
}));

vi.mock('@/services/emailHistoryService', () => ({
  listEmailHistory: vi.fn(),
  getEmailHistoryItem: vi.fn(),
  archiveEmailHistoryItem: vi.fn(),
  restoreEmailHistoryItem: vi.fn(),
  duplicateEmailHistoryItem: vi.fn(),
  toggleEmailHistoryFavorite: vi.fn(),
  deleteEmailHistoryItem: vi.fn(),
}));

vi.mock('@/services/emailVersionService', () => ({
  listDraftVersions: vi.fn(),
  getDraftVersion: vi.fn(),
  createDraftVersionCheckpoint: vi.fn(),
  restoreDraftVersion: vi.fn(),
  compareDraftVersions: vi.fn(),
  deleteDraftVersion: vi.fn(),
}));

vi.mock('@/services/emailSearchService', () => ({
  searchEmailsAndTemplates: vi.fn(),
  getSearchSuggestions: vi.fn(),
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

import * as templateService from '@/services/emailTemplateService';
import * as historyService from '@/services/emailHistoryService';
import * as versionService from '@/services/emailVersionService';
import * as searchService from '@/services/emailSearchService';

const MOCK_USER = {
  id: 'user-1',
  email: 'alice@example.com',
  first_name: 'Alice',
  last_name: 'Morgan',
};

function renderWithProviders(ui, { route = '/app/templates' } = {}) {
  return render(
    <MemoryRouter initialEntries={[route]}>
      <AuthContext.Provider value={{ user: MOCK_USER, isAuthenticated: true, loading: false }}>
        <ToastProvider>{ui}</ToastProvider>
      </AuthContext.Provider>
    </MemoryRouter>,
  );
}

const SAMPLE_TEMPLATE = {
  id: 'tpl-1',
  name: 'Interview Follow-up Note',
  description: 'Thank the interviewer and reiterate interest.',
  category: 'interview_follow_up',
  category_label: 'Interview Follow-up',
  category_group: 'career',
  subject: 'Thank you, {{recipient_name}} — {{role_title}}',
  body_html: '<p>Hi {{recipient_name}}, thank you for discussing {{role_title}}.</p>',
  body_text: 'Hi {{recipient_name}}, thank you for discussing {{role_title}}.',
  snippet: 'Hi {{recipient_name}}, thank you for discussing {{role_title}}.',
  tags: ['career', 'interview'],
  is_favorite: false,
  is_archived: false,
  usage_count: 3,
  variables: [
    {
      id: 'v-1',
      variable_name: 'recipient_name',
      display_label: 'Recipient Name',
      required: true,
      default_value: '',
    },
    {
      id: 'v-2',
      variable_name: 'role_title',
      display_label: 'Role Title',
      required: false,
      default_value: 'Product Engineer',
    },
  ],
  updated_at: '2026-12-01T10:00:00Z',
};

describe('Phase 13 — Templates, History, Versions & Advanced Search', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('detects placeholders and substitutes plain-text preview safely without eval', () => {
    const vars = detectTemplateVariables(
      'Hi {{recipient_name}}',
      '<p>Regarding {{project_name}} and {{invalid.expr}}</p>',
    );
    expect(vars).toEqual(['recipient_name', 'project_name']);

    const rendered = substitutePlainTextPreview('Hi {{recipient_name}}, welcome to {{company_name}}', {
      recipient_name: 'Sam',
    });
    expect(rendered).toBe('Hi Sam, welcome to {{company_name}}');
  });

  it('renders TemplateLibrary, loads templates, and opens Preview with variable replacement', async () => {
    templateService.listTemplates.mockResolvedValue({
      items: [SAMPLE_TEMPLATE],
      counts: { active: 1, favorites: 0, archived: 0 },
      pagination: { page: 1, page_size: 24, total: 1, total_pages: 1, has_next: false, has_previous: false },
    });
    templateService.getTemplateCategories.mockResolvedValue([]);
    templateService.previewTemplate.mockResolvedValue({
      template_id: 'tpl-1',
      preview: {
        is_valid: true,
        missing_required: [],
        rendered_subject: 'Thank you, Jordan — Product Engineer',
        rendered_body_html: '<p>Hi Jordan, thank you for discussing Product Engineer.</p>',
        rendered_body_text: 'Hi Jordan, thank you for discussing Product Engineer.',
      },
    });

    renderWithProviders(<TemplateLibrary section="all" />);

    expect(await screen.findByText('Interview Follow-up Note')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Preview/i }));

    const recipientInput = await screen.findByLabelText(/Recipient Name/i);
    fireEvent.change(recipientInput, { target: { value: 'Jordan' } });

    expect(screen.getByText(/Thank you, Jordan — Product Engineer/i)).toBeInTheDocument();
  });

  it('validates missing required variables inside TemplatePreview before applying', async () => {
    templateService.previewTemplate.mockRejectedValue({
      message: 'Please fill in all required template variables before applying.',
      errors: { missing_required: ['recipient_name'] },
    });

    const onReplaceDraft = vi.fn();
    renderWithProviders(
      <TemplatePreview
        template={SAMPLE_TEMPLATE}
        open
        onClose={vi.fn()}
        mode="compose"
        onReplaceDraft={onReplaceDraft}
        onInsertAtCursor={vi.fn()}
      />,
    );

    fireEvent.click(screen.getByRole('button', { name: /Replace Email Content/i }));

    expect(await screen.findByText(/Fill in the required fields/i)).toBeInTheDocument();
    expect(onReplaceDraft).not.toHaveBeenCalled();
  });

  it('renders EmailHistoryPage with filter tabs and handles archive/restore actions', async () => {
    historyService.listEmailHistory.mockResolvedValue({
      items: [
        {
          id: 'draft-101',
          subject: 'Q4 Launch Plan',
          snippet: 'Sharing final Q4 rollout milestones.',
          status: 'draft',
          source_type: 'ai_generated',
          ai_generated: true,
          is_favorite: true,
          is_archived: false,
          is_deleted: false,
          to_recipients: ['lead@example.com'],
          word_count: 42,
          attachment_count: 1,
          version_count: 3,
          updated_at: '2026-12-01T12:00:00Z',
        },
      ],
      counts: { all: 1, favorites: 1, ai_generated: 1, archived: 0, trash: 0 },
      pagination: { page: 1, page_size: 20, total: 1, total_pages: 1, has_next: false, has_previous: false },
    });
    historyService.archiveEmailHistoryItem.mockResolvedValue({
      id: 'draft-101',
      status: 'archived',
    });

    renderWithProviders(<EmailHistoryPage />, { route: '/app/email/history' });

    expect(await screen.findByText('Q4 Launch Plan')).toBeInTheDocument();
    expect(screen.getByText(/Versions \(3\)/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Archive Q4 Launch Plan/i }));
    await waitFor(() => {
      expect(historyService.archiveEmailHistoryItem).toHaveBeenCalledWith('draft-101', true);
    });
  });

  it('renders VersionHistory, computes side-by-side comparison, and confirms version restore', async () => {
    versionService.listDraftVersions.mockResolvedValue({
      draft: { id: 'draft-1', subject: 'Updated Proposal', word_count: 25 },
      items: [
        {
          id: 'ver-2',
          version_number: 2,
          subject_snapshot: 'Updated Proposal',
          body_text_snapshot: 'Updated timeline with Q4 deliverables.',
          snippet: 'Updated timeline with Q4 deliverables.',
          word_count: 5,
          character_count: 38,
          change_source: 'manual_checkpoint',
          change_source_label: 'Checkpoint',
          change_description: 'Before leadership review',
          created_at: '2026-12-01T14:00:00Z',
        },
        {
          id: 'ver-1',
          version_number: 1,
          subject_snapshot: 'Initial Proposal',
          body_text_snapshot: 'Initial timeline.',
          snippet: 'Initial timeline.',
          word_count: 2,
          character_count: 17,
          change_source: 'initial',
          change_source_label: 'Initial Version',
          change_description: 'Initial draft',
          created_at: '2026-12-01T11:00:00Z',
        },
      ],
      pagination: { page: 1, page_size: 50, total: 2, total_pages: 1, has_next: false, has_previous: false },
    });

    versionService.compareDraftVersions.mockResolvedValue({
      draft_id: 'draft-1',
      previous: { label: 'Version 1', created_at: '2026-12-01T11:00:00Z', word_count: 2 },
      current: { label: 'Current Draft', created_at: '2026-12-01T14:00:00Z', word_count: 5 },
      comparison: {
        has_changes: true,
        subject_changed: true,
        previous_subject: 'Initial Proposal',
        current_subject: 'Updated Proposal',
        subject_segments: [
          { type: 'removed', text: 'Initial' },
          { type: 'added', text: 'Updated' },
          { type: 'equal', text: ' Proposal' },
        ],
        diff_rows: [
          {
            type: 'modified',
            previous_line_number: 1,
            current_line_number: 1,
            previous_text: 'Initial timeline.',
            current_text: 'Updated timeline with Q4 deliverables.',
            inline_segments: [
              { type: 'removed', text: 'Initial' },
              { type: 'added', text: 'Updated' },
              { type: 'equal', text: ' timeline with Q4 deliverables.' },
            ],
          },
        ],
        summary: {
          added_lines: 0,
          removed_lines: 0,
          modified_lines: 1,
          word_delta: 3,
          character_delta: 21,
        },
      },
    });

    versionService.restoreDraftVersion.mockResolvedValue({
      draft: { id: 'draft-1', subject: 'Initial Proposal', body_html: '<p>Initial timeline.</p>' },
      version: { id: 'ver-3', version_number: 3 },
    });

    const onRestored = vi.fn();
    renderWithProviders(<VersionHistory draftId="draft-1" onVersionRestored={onRestored} />);

    expect(await screen.findByText('Version 2')).toBeInTheDocument();
    expect(screen.getByText('Version 1')).toBeInTheDocument();

    // Compare Version 1 with Current
    const compareButtons = screen.getAllByRole('button', { name: /Compare with Current/i });
    fireEvent.click(compareButtons[1]);

    expect(await screen.findByText(/Subject Line Changes/i)).toBeInTheDocument();
    expect(screen.getByText(/Words: \+3/i)).toBeInTheDocument();

    // Restore Version 1 requires explicit confirmation dialog
    const restoreButtons = screen.getAllByRole('button', { name: /^Restore$/i });
    fireEvent.click(restoreButtons[1]);

    expect(await screen.findByText(/Restore Version 1\?/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Restore Version 1/i }));

    await waitFor(() => {
      expect(versionService.restoreDraftVersion).toHaveBeenCalledWith('draft-1', 'ver-1');
      expect(onRestored).toHaveBeenCalled();
    });
  });

  it('renders AdvancedSearchPage with server results, filters, and suggestions', async () => {
    searchService.searchEmailsAndTemplates.mockResolvedValue({
      items: [
        {
          result_type: 'draft',
          id: 'd-1',
          title: 'Partnership Proposal',
          subject: 'Partnership Proposal',
          snippet: 'Exploring a joint partnership for Q4.',
          to_recipients: ['partner@acme.io'],
          ai_generated: false,
          is_favorite: true,
          word_count: 18,
          version_count: 2,
          updated_at: '2026-12-01T09:00:00Z',
        },
      ],
      terms: ['partnership'],
      counts: { total: 1, drafts: 1, templates: 0 },
      pagination: { page: 1, page_size: 20, total: 1, total_pages: 1, has_next: false, has_previous: false },
    });
    searchService.getSearchSuggestions.mockResolvedValue([
      { text: 'Partnership Proposal', type: 'subject' },
    ]);

    renderWithProviders(<AdvancedSearchPage />, { route: '/app/search' });

    expect(await screen.findByText(/Partnership Proposal/i)).toBeInTheDocument();
    expect(screen.getByText(/Total: 1/i)).toBeInTheDocument();
  });

  it('exposes Phase 13 Use Template, Save as Template, and Versions controls inside ComposeEmail while preserving draft fields', async () => {
    templateService.listTemplates.mockResolvedValue({
      items: [SAMPLE_TEMPLATE],
      counts: { active: 1, favorites: 0, archived: 0 },
      pagination: { page: 1, page_size: 20, total: 1, total_pages: 1 },
    });
    templateService.createTemplate.mockResolvedValue({
      ...SAMPLE_TEMPLATE,
      id: 'tpl-saved',
      name: 'Existing Draft Template',
    });

    const initialDraft = {
      id: 'draft-keep-uuid',
      from_email: 'alice@example.com',
      to_recipients: ['client@example.com'],
      cc_recipients: [],
      bcc_recipients: [],
      subject: 'Existing Draft',
      body_html: '<p>Existing draft body content.</p>',
      body_text: 'Existing draft body content.',
      status: 'draft',
      is_starred: false,
      attachments: [],
    };

    renderWithProviders(<ComposeEmail initialDraft={initialDraft} />);

    // Verify all Phase 13 buttons are available alongside Phase 10-12 tools
    expect(screen.getByRole('button', { name: /Use Template/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Save as Template/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Versions/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /AI Generate/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /AI Improve/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Smart Reply/i })).toBeInTheDocument();

    // Open Save as Template modal and save
    fireEvent.click(screen.getByRole('button', { name: /Save as Template/i }));
    const nameInput = await screen.findByLabelText(/Template Name/i);
    fireEvent.change(nameInput, { target: { value: 'Existing Draft Template' } });
    fireEvent.click(screen.getByRole('button', { name: /^Save Template$/i }));

    await waitFor(() => {
      expect(templateService.createTemplate).toHaveBeenCalledWith(
        expect.objectContaining({
          name: 'Existing Draft Template',
          subject: 'Existing Draft',
        }),
      );
    });
  });
});
