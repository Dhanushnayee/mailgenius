import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';

const mockNavigate = vi.fn();

vi.mock('react-router-dom', async () => {
  const actual = await vi.importActual('react-router-dom');
  return {
    ...actual,
    useNavigate: () => mockNavigate,
  };
});

vi.mock('@/hooks/useUserProfile', () => ({
  useUserProfile: () => ({
    profile: { timezone: 'America/New_York', full_name: 'Demo User' },
    preferences: { timezone: 'America/New_York' },
  }),
}));

vi.mock('@/services/scheduledEmailService', () => ({
  default: {
    list: vi.fn(),
    getById: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    reschedule: vi.fn(),
    cancel: vi.fn(),
    reconcile: vi.fn(),
  },
}));

vi.mock('@/services/followupService', () => ({
  default: {
    list: vi.fn(),
    getById: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    complete: vi.fn(),
    snooze: vi.fn(),
    cancel: vi.fn(),
    generateDraft: vi.fn(),
  },
}));

vi.mock('@/services/automationService', () => ({
  default: {
    list: vi.fn(),
    getTemplates: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    remove: vi.fn(),
    pause: vi.fn(),
    resume: vi.fn(),
    approveSend: vi.fn(),
    runManually: vi.fn(),
    getExecutions: vi.fn(),
  },
}));

import scheduledEmailService from '@/services/scheduledEmailService';
import followupService from '@/services/followupService';
import automationService from '@/services/automationService';
import ScheduleSendModal from '@/components/scheduling/ScheduleSendModal';
import ScheduledEmailsPage from '@/pages/app/scheduling/ScheduledEmailsPage';
import FollowUpsPage from '@/pages/app/followups/FollowUpsPage';
import AutomationsPage from '@/pages/app/automation/AutomationsPage';

function renderWithRouter(ui) {
  return render(<MemoryRouter>{ui}</MemoryRouter>);
}

describe('Phase 18 — Scheduling, Follow-ups & Email Automation UI', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe('ScheduleSendModal', () => {
    it('enforces explicit confirmation checkbox and handles DST ambiguous fall-back candidates', async () => {
      const user = userEvent.setup();
      const onScheduled = vi.fn();
      const onClose = vi.fn();

      // First submission returns server-side DST ambiguous error with 2 candidates
      scheduledEmailService.create
        .mockRejectedValueOnce({
          response: {
            data: {
              message: 'Local time occurs twice during DST fall-back.',
              code: 'dst_ambiguous_time',
              errors: {
                details: {
                  candidates: [
                    {
                      dst_fold: 0,
                      label: 'First occurrence: 2026-11-01 01:30 EDT (UTC-04:00)',
                      utc_iso: '2026-11-01T05:30:00+00:00',
                    },
                    {
                      dst_fold: 1,
                      label: 'Second occurrence: 2026-11-01 01:30 EST (UTC-05:00)',
                      utc_iso: '2026-11-01T06:30:00+00:00',
                    },
                  ],
                },
              },
            },
          },
        })
        .mockResolvedValueOnce({
          id: 'sched-1',
          status: 'scheduled',
          local_label: '2026-11-01 01:30 (America/New_York, EST / UTC-05:00)',
        });

      renderWithRouter(
        <ScheduleSendModal
          open
          onClose={onClose}
          onScheduled={onScheduled}
          senderEmail="me@gmail.com"
          toEmails={['client@example.com']}
          subject="Q4 Review"
          bodyText="Hello team, here is the Q4 review."
          defaultTimezone="America/New_York"
          initialDate="2026-11-01"
          initialTime="01:30"
        />,
      );

      expect(screen.getByText('Scheduled Email Summary')).toBeInTheDocument();
      expect(screen.getByText(/client@example\.com/)).toBeInTheDocument();

      const confirmBtn = screen.getByRole('button', { name: /Confirm Schedule Send/i });
      expect(confirmBtn).toBeDisabled();

      const checkbox = screen.getByRole('checkbox');
      await user.click(checkbox);
      expect(confirmBtn).toBeEnabled();

      await user.click(confirmBtn);

      await waitFor(() => {
        expect(screen.getByText(/Ambiguous Daylight Saving Time detected/i)).toBeInTheDocument();
      });

      const secondOption = screen.getByLabelText(/Second occurrence: 2026-11-01 01:30 EST/i);
      await user.click(secondOption);
      await user.click(confirmBtn);

      await waitFor(() => {
        expect(scheduledEmailService.create).toHaveBeenCalledTimes(2);
      });
      expect(scheduledEmailService.create.mock.calls[1][0]).toMatchObject({
        local_date: '2026-11-01',
        local_time: '01:30',
        timezone: 'America/New_York',
        dst_fold: 1,
        confirmed: true,
      });
      expect(onScheduled).toHaveBeenCalled();
    });
  });

  describe('ScheduledEmailsPage', () => {
    it('renders honest Accepted by Gmail & Outcome Uncertain statuses, calendar view, and reconcile action', async () => {
      const user = userEvent.setup();
      const sampleItems = [
        {
          id: 's-1',
          subject: 'Board Update',
          to_emails: ['board@example.com'],
          cc_emails: [],
          bcc_emails: [],
          sender_email: 'founder@gmail.com',
          status: 'sent',
          status_label: 'Accepted by Gmail',
          timezone: 'America/New_York',
          local_date: '2026-12-10',
          local_time: '09:00',
          local_label: '2026-12-10 09:00 (America/New_York, EST / UTC-05:00)',
          body_text: 'Board deck link inside.',
          attempts: [],
        },
        {
          id: 's-2',
          subject: 'Invoice Reminder',
          to_emails: ['ap@example.com'],
          cc_emails: [],
          bcc_emails: [],
          sender_email: 'founder@gmail.com',
          status: 'outcome_unknown',
          status_label: 'Outcome Uncertain',
          timezone: 'America/New_York',
          local_date: '2026-12-11',
          local_time: '14:00',
          local_label: '2026-12-11 14:00 (America/New_York, EST / UTC-05:00)',
          body_text: 'Please check invoice #42.',
          can_reconcile: true,
          last_error_message: 'Connection timed out while contacting Gmail.',
          attempts: [],
        },
      ];

      scheduledEmailService.list.mockResolvedValue({
        items: sampleItems,
        status_counts: { scheduled: 0, processing: 0, sent: 1, outcome_unknown: 1, cancelled: 0 },
      });
      scheduledEmailService.getById.mockResolvedValue(sampleItems[1]);
      scheduledEmailService.reconcile.mockResolvedValue({
        scheduled_email: { ...sampleItems[1], status: 'sent', status_label: 'Accepted by Gmail' },
      });

      renderWithRouter(<ScheduledEmailsPage />);

      await waitFor(() => {
        expect(screen.getByText('Board Update')).toBeInTheDocument();
      });
      expect(screen.getAllByText('Accepted by Gmail').length).toBeGreaterThan(0);
      expect(screen.getAllByText('Outcome Uncertain').length).toBeGreaterThan(0);

      // Switch to Calendar grouped view
      await user.click(screen.getByRole('button', { name: /Calendar/i }));
      expect(screen.getByText('2026-12-10')).toBeInTheDocument();
      expect(screen.getByText('2026-12-11')).toBeInTheDocument();

      // Select uncertain email and trigger read-only reconcile
      await user.click(screen.getByText('Invoice Reminder'));
      await waitFor(() => {
        expect(scheduledEmailService.getById).toHaveBeenCalledWith('s-2');
      });

      const reconcileBtn = await screen.findByRole('button', { name: /Check Status|Reconcile/i });
      await user.click(reconcileBtn);
      await waitFor(() => {
        expect(scheduledEmailService.reconcile).toHaveBeenCalledWith('s-2');
      });
    });
  });

  describe('FollowUpsPage', () => {
    it('shows honest source distinction, supports snooze & complete, and opens AI draft Compose handoff', async () => {
      const user = userEvent.setup();
      const followups = [
        {
          id: 'f-1',
          subject: 'Partnership Proposal',
          recipient_email: 'partner@example.com',
          recipient_name: 'Alex',
          source_type: 'gmail_received',
          source_label: 'Synced Gmail Received Message',
          status: 'pending',
          bucket: 'overdue',
          priority: 'high',
          remind_at_utc: '2026-12-04T15:00:00Z',
          original_remind_at_utc: '2026-12-04T15:00:00Z',
          local_label: '2026-12-04 10:00 (America/New_York)',
          snooze_count: 0,
          purpose: 'Reply with dates',
        },
        {
          id: 'f-2',
          subject: 'Sent Onboarding Email',
          recipient_email: 'newbie@example.com',
          source_type: 'mailgenius_sent',
          source_label: 'Sent via MailGenius',
          status: 'pending',
          bucket: 'upcoming',
          priority: 'medium',
          remind_at_utc: '2026-12-12T15:00:00Z',
          original_remind_at_utc: '2026-12-12T15:00:00Z',
          local_label: '2026-12-12 10:00 (America/New_York)',
          snooze_count: 0,
        },
      ];

      followupService.list.mockResolvedValue({
        items: followups,
        counts: { all: 2, overdue: 1, today: 0, upcoming: 1, snoozed: 0, completed: 0 },
      });
      followupService.snooze.mockResolvedValue({ ...followups[0], status: 'snoozed', snooze_count: 1 });
      followupService.generateDraft.mockResolvedValue({
        auto_sent: false,
        disclaimer: 'Review required — MailGenius never auto-sends AI drafts.',
        variations: [
          {
            index: 1,
            subject: 'Follow-up: Partnership Proposal',
            body_text: 'Hi Alex, checking in on the partnership proposal.',
            objective_fit: 'Concise professional follow-up',
            missing_context_notes: ['Add your preferred meeting window.'],
            auto_sent: false,
          },
        ],
      });

      renderWithRouter(<FollowUpsPage />);

      await waitFor(() => {
        expect(screen.getByText('Partnership Proposal')).toBeInTheDocument();
      });
      expect(screen.getByText(/Synced Gmail Received/i)).toBeInTheDocument();
      expect(screen.getByText(/Sent via MailGenius/i)).toBeInTheDocument();

      // Snooze 24h
      await user.click(screen.getAllByRole('button', { name: /Snooze 24h/i })[0]);
      await waitFor(() => {
        expect(followupService.snooze).toHaveBeenCalledWith('f-1', { snooze_hours: 24 });
      });

      // Open AI Follow-up Draft modal -> generate -> insert into Compose
      await user.click(screen.getAllByRole('button', { name: /AI Follow-up Draft/i })[0]);
      await user.click(screen.getByRole('button', { name: /Generate Suggestions/i }));

      await waitFor(() => {
        expect(screen.getByText('Draft Only · Not Sent')).toBeInTheDocument();
      });
      expect(screen.getByText('Add your preferred meeting window.')).toBeInTheDocument();

      await user.click(screen.getByRole('button', { name: /Insert into Compose/i }));
      expect(mockNavigate).toHaveBeenCalledWith(
        '/app/email/compose',
        expect.objectContaining({
          state: expect.objectContaining({
            recipientEmail: 'partner@example.com',
            subject: 'Follow-up: Partnership Proposal',
          }),
        }),
      );
    });
  });

  describe('AutomationsPage', () => {
    it('shows starter templates, unapproved send warning, unavailable realtime trigger note, and execution history', async () => {
      const user = userEvent.setup();
      const templates = [
        { key: 't1', name: '3-Day Post-Send Follow-up', description: 'Safe reminder', requires_send_approval: false, trigger_type: 'scheduled_email_terminal_state', action_type: 'create_followup_reminder', conditions: [], action_config: {} },
        { key: 't2', name: 'Failed Send Alert', description: 'In-app alert', requires_send_approval: false, trigger_type: 'scheduled_email_terminal_state', action_type: 'send_in_app_notification', conditions: [], action_config: {} },
        { key: 't3', name: 'Urgent AI Draft', description: 'Draft only', requires_send_approval: false, trigger_type: 'followup_due', action_type: 'generate_ai_followup_suggestion', conditions: [], action_config: {} },
        { key: 't4', name: 'Proposal Draft', description: 'Internal draft', requires_send_approval: false, trigger_type: 'followup_due', action_type: 'create_compose_draft', conditions: [], action_config: {} },
        { key: 't5', name: 'Post-Sync Alert', description: 'Notify after sync', requires_send_approval: false, trigger_type: 'gmail_sync_completed', action_type: 'send_in_app_notification', conditions: [], action_config: {} },
        { key: 't6', name: 'Reviewed Check-in', description: 'Starts paused', requires_send_approval: true, trigger_type: 'manual_run', action_type: 'create_scheduled_email', conditions: [], action_config: {} },
      ];
      const rules = [
        {
          id: 'a-1',
          name: 'Client Weekly Check-in',
          description: 'Queues a reviewed email',
          status: 'paused',
          trigger_type: 'manual_run',
          action_type: 'create_scheduled_email',
          requires_send_approval: true,
          explicit_send_authorized: false,
          total_executions: 1,
          max_executions_per_day: 20,
          action_config: {
            to_emails: ['client@example.com'],
            subject: 'Check-in',
            body_text: 'Hi!',
            delay_minutes: 15,
          },
        },
      ];

      automationService.list.mockResolvedValue({
        items: rules,
        counts: { all: 1, active: 0, paused: 1, needs_approval: 1 },
      });
      automationService.getTemplates.mockResolvedValue({
        templates,
        capabilities: {
          triggers: [
            { type: 'manual_run', label: 'Manual Run', available: true },
            {
              type: 'gmail_realtime_push',
              label: 'Instant Gmail Incoming Email (Webhook)',
              available: false,
              reason: 'Not configured in this phase.',
            },
          ],
        },
      });
      automationService.approveSend.mockResolvedValue({
        ...rules[0],
        explicit_send_authorized: true,
      });
      automationService.getExecutions.mockResolvedValue({
        items: [
          {
            id: 'ex-1',
            status: 'blocked_approval',
            trigger_type: 'manual_run',
            safe_message: 'Explicit send approval is required before queuing email.',
            started_at: '2026-12-05T12:00:00Z',
          },
        ],
      });

      renderWithRouter(<AutomationsPage />);

      await waitFor(() => {
        expect(screen.getByText('Client Weekly Check-in')).toBeInTheDocument();
      });
      expect(screen.getByText('3-Day Post-Send Follow-up')).toBeInTheDocument();
      expect(screen.getByText('Reviewed Check-in')).toBeInTheDocument();
      expect(screen.getByText(/Real-time Gmail incoming email webhooks/i)).toBeInTheDocument();

      // Resume button must remain disabled until explicitly approved
      expect(screen.getByRole('button', { name: /Resume/i })).toBeDisabled();

      // Open Send Approval modal and approve
      await user.click(screen.getByRole('button', { name: /Review & Approve Sending/i }));
      const approveBtn = screen.getByRole('button', { name: /^Approve Sending$/i });
      expect(approveBtn).toBeDisabled();
      await user.click(screen.getByRole('checkbox'));
      expect(approveBtn).toBeEnabled();
      await user.click(approveBtn);
      await waitFor(() => {
        expect(automationService.approveSend).toHaveBeenCalledWith('a-1', { confirmed: true });
      });

      // Open execution history modal
      await user.click(screen.getByRole('button', { name: /Executions/i }));
      await waitFor(() => {
        expect(automationService.getExecutions).toHaveBeenCalledWith('a-1');
      });
      expect(
        await screen.findByText(/Explicit send approval is required before queuing email/i),
      ).toBeInTheDocument();
    });
  });
});
