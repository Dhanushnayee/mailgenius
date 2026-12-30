import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';

import {
  ATS_ESTIMATE_DISCLAIMER,
  DEFAULT_VOICE_LANGUAGES,
  DOCUMENT_COMPARISON_DISCLAIMER,
  OCR_LIMITATION_NOTE,
  VOICE_PRIVACY_DISCLOSURE,
} from '@/constants/phase17';

vi.mock('@/services/resumeService', () => ({
  resumeService: {
    listResumes: vi.fn(),
    getResume: vi.fn(),
    uploadResume: vi.fn(),
    parseResume: vi.fn(),
    analyzeResume: vi.fn(),
    matchJobDescription: vi.fn(),
    improveResume: vi.fn(),
    updateResume: vi.fn(),
    deleteResume: vi.fn(),
    compareResumes: vi.fn(),
    exportReport: vi.fn(),
  },
}));

vi.mock('@/services/documentAIService', () => ({
  documentAIService: {
    listDocuments: vi.fn(),
    searchDocuments: vi.fn(),
    getDocument: vi.fn(),
    getDocumentStatus: vi.fn(),
    uploadDocument: vi.fn(),
    summarizeDocument: vi.fn(),
    askQuestion: vi.fn(),
    extractStructured: vi.fn(),
    compareDocuments: vi.fn(),
    deleteDocument: vi.fn(),
  },
}));

vi.mock('@/services/voiceEmailService', () => ({
  voiceEmailService: {
    getLanguages: vi.fn(),
    transcribeAudio: vi.fn(),
    generateEmailFromTranscript: vi.fn(),
  },
}));

vi.mock('@/hooks/useUserProfile', () => ({
  useUserProfile: () => ({
    preferences: {
      default_email_tone: 'professional',
      preferred_writing_language: 'en',
    },
  }),
}));

import { resumeService } from '@/services/resumeService';
import { documentAIService } from '@/services/documentAIService';
import { voiceEmailService } from '@/services/voiceEmailService';
import ResumeAIPage from '@/pages/app/resume/ResumeAIPage';
import DocumentAIPage from '@/pages/app/documents/DocumentAIPage';
import VoiceEmailPage from '@/pages/app/voice/VoiceEmailPage';

function ComposeStateProbe() {
  const location = useLocation();
  return (
    <div data-testid="compose-probe">
      <span data-testid="probe-subject">{location.state?.generatedSubject || ''}</span>
      <span data-testid="probe-html">{location.state?.generatedBodyHtml || ''}</span>
      <span data-testid="probe-text">{location.state?.generatedBodyText || ''}</span>
    </div>
  );
}

const SAMPLE_RESUME = {
  id: 'res-1',
  title: 'Ananya Backend CV',
  original_filename: 'ananya_cv.pdf',
  file_size: 48200,
  page_count: 2,
  version_number: 1,
  processing_status: 'completed',
  extracted_text_length: 1850,
  extracted_text: 'Ananya Reddy\nSenior Backend Engineer\nPython, Django, PostgreSQL',
  uploaded_at: '2026-12-01T10:00:00Z',
  parsed_profile: {
    personal_info: {
      full_name: 'Ananya Reddy',
      headline: 'Senior Backend Engineer',
      email: 'ananya@example.com',
      phone: '',
      location: 'Hyderabad, India',
    },
    professional_summary: 'Backend engineer specializing in Django and PostgreSQL.',
    education: [],
    work_experience: [],
    skills: { languages: ['Python'], frameworks: ['Django'] },
    projects: [],
    certifications: [],
    achievements: [],
    uncertain_fields: ['phone'],
  },
  effective_profile: {
    personal_info: {
      full_name: 'Ananya Reddy',
      headline: 'Senior Backend Engineer',
      email: 'ananya@example.com',
      phone: '',
      location: 'Hyderabad, India',
    },
    professional_summary: 'Backend engineer specializing in Django and PostgreSQL.',
    education: [],
    work_experience: [],
    skills: { languages: ['Python'], frameworks: ['Django'] },
    projects: [],
    certifications: [],
    achievements: [],
    uncertain_fields: ['phone'],
  },
  has_user_corrections: false,
  safe_error_message: '',
};

const SAMPLE_ANALYSIS = {
  id: 'ana-1',
  analysis_type: 'quality_ats',
  analysis_version: 1,
  quality_score: 84,
  ats_estimated_score: 79,
  is_estimate: true,
  ats_disclaimer: ATS_ESTIMATE_DISCLAIMER,
  score_breakdown: { structure: 88, clarity: 82, keyword_coverage: 76 },
  missing_information: ['GitHub portfolio link'],
  weak_sections: [],
  recommendations: [
    { priority: 'high', section: 'experience', suggestion: 'Add measurable latency metrics.' },
  ],
  created_at: '2026-12-01T10:05:00Z',
};

describe('Phase 17 — Resume AI, Document AI & Voice-to-Email', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    delete window.SpeechRecognition;
    delete window.webkitSpeechRecognition;
  });

  afterEach(() => {
    delete window.SpeechRecognition;
    delete window.webkitSpeechRecognition;
  });

  it('renders Resume AI list, ATS estimate disclaimer, JD matching, and delete confirmation', async () => {
    resumeService.listResumes.mockResolvedValue({ data: { resumes: [SAMPLE_RESUME] } });
    resumeService.getResume.mockResolvedValue({
      data: { resume: SAMPLE_RESUME, recent_analyses: [SAMPLE_ANALYSIS] },
    });
    resumeService.matchJobDescription.mockResolvedValue({
      data: {
        analysis: {
          id: 'ana-match-1',
          analysis_type: 'job_match',
          analysis_version: 2,
          job_title: 'Staff Backend Engineer',
          ats_estimated_score: 74,
          is_estimate: true,
          ats_disclaimer: ATS_ESTIMATE_DISCLAIMER,
          match_details: {
            estimated_match_score: 74,
            required_skills_found: ['Python', 'Django'],
            required_skills_missing: ['Kubernetes'],
            keyword_coverage_notes: ['Terraform missing'],
            honest_recommendations: [
              { priority: 'high', area: 'projects', suggestion: 'Highlight distributed caching work.' },
            ],
          },
          created_at: '2026-12-01T10:15:00Z',
        },
      },
    });
    resumeService.deleteResume.mockResolvedValue({ data: { deleted: true } });

    render(
      <MemoryRouter initialEntries={['/app/resume-ai/res-1']}>
        <Routes>
          <Route path="/app/resume-ai" element={<ResumeAIPage />} />
          <Route path="/app/resume-ai/:resumeId" element={<ResumeAIPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findAllByText('Ananya Backend CV')).not.toHaveLength(0);
    expect(await screen.findByText(/Application-generated estimate only/i)).toBeInTheDocument();
    expect(screen.getAllByText(/84/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/79/).length).toBeGreaterThan(0);

    // Open Job Match tab and submit JD
    fireEvent.click(screen.getByRole('tab', { name: /Job Match/i }));
    const jdInput = screen.getByPlaceholderText(/Paste the full job description/i);
    fireEvent.change(jdInput, {
      target: {
        value:
          'We need a backend engineer skilled in Python, Django, PostgreSQL, Kubernetes, and Terraform for cloud services.',
      },
    });
    fireEvent.click(screen.getByRole('button', { name: /Analyze Job Relevance/i }));

    await waitFor(() => {
      expect(resumeService.matchJobDescription).toHaveBeenCalledWith(
        'res-1',
        expect.objectContaining({ jobDescription: expect.stringContaining('Kubernetes') }),
      );
    });
    expect(await screen.findByText('Kubernetes')).toBeInTheDocument();

    // Open delete confirmation dialog and confirm
    const deleteButtons = screen.getAllByRole('button', { name: /^Delete$/i });
    fireEvent.click(deleteButtons[0]);
    expect(await screen.findByText(/Delete resume permanently\?/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Delete Resume/i }));
    await waitFor(() => {
      expect(resumeService.deleteResume).toHaveBeenCalledWith('res-1');
    });
  });

  it('rejects unsupported resume file extensions client-side', async () => {
    resumeService.listResumes.mockResolvedValue({ data: { resumes: [] } });

    render(
      <MemoryRouter initialEntries={['/app/resume-ai/upload']}>
        <Routes>
          <Route path="/app/resume-ai/upload" element={<ResumeAIPage defaultShowUpload />} />
        </Routes>
      </MemoryRouter>,
    );

    const fileInput = document.querySelector('input[type="file"]');
    expect(fileInput).not.toBeNull();
    const badFile = new File(['bad'], 'malware.exe', { type: 'application/octet-stream' });
    fireEvent.change(fileInput, { target: { files: [badFile] } });

    expect(await screen.findByText(/Unsupported format/i)).toBeInTheDocument();
    expect(resumeService.uploadResume).not.toHaveBeenCalled();
  });

  it('renders Document AI scanned PDF OCR notice, grounded Q&A not-found state, and non-legal comparison disclaimer', async () => {
    const readyDocA = {
      id: 'doc-a',
      title: 'Vendor Policy v1',
      original_filename: 'policy_v1.pdf',
      document_type: 'pdf',
      file_size: 24000,
      page_count: 3,
      chunk_count: 4,
      processing_status: 'completed',
      extracted_text_length: 920,
      extracted_text: 'Refund window is 14 days.',
      uploaded_at: '2026-12-01T09:00:00Z',
    };
    const readyDocB = {
      ...readyDocA,
      id: 'doc-b',
      title: 'Vendor Policy v2',
      original_filename: 'policy_v2.pdf',
    };
    const ocrDoc = {
      id: 'doc-ocr',
      title: 'Scanned Receipt',
      original_filename: 'receipt_scan.pdf',
      document_type: 'pdf',
      file_size: 95000,
      page_count: 1,
      chunk_count: 0,
      processing_status: 'ocr_required',
      safe_error_message: OCR_LIMITATION_NOTE,
      extracted_text_length: 0,
      extracted_text: '',
      uploaded_at: '2026-12-02T09:00:00Z',
    };

    documentAIService.listDocuments.mockResolvedValue({
      data: { documents: [readyDocA, readyDocB, ocrDoc], count: 3, has_next: false },
    });
    documentAIService.getDocument.mockImplementation(async (id) => {
      if (id === 'doc-ocr') {
        return { data: { document: ocrDoc, interactions: [] } };
      }
      return {
        data: {
          document: readyDocA,
          interactions: [
            {
              id: 'int-1',
              operation_type: 'ask',
              result_payload: {
                question: 'What is the CEO salary?',
                found_in_document: false,
                answer: 'This detail does not appear in the uploaded document.',
                citations: [],
              },
              created_at: '2026-12-01T09:10:00Z',
            },
          ],
        },
      };
    });
    documentAIService.compareDocuments.mockResolvedValue({
      data: {
        comparison: {
          summary: 'Refund window changed from 14 to 30 days.',
          is_legal_review: false,
          disclaimer: DOCUMENT_COMPARISON_DISCLAIMER,
          similarities: ['Same support policy'],
          differences: [{ topic: 'Refund window', document_a: '14 days', document_b: '30 days' }],
          changed_values_or_dates: [{ item: 'Refund window', value_in_a: '14 days', value_in_b: '30 days' }],
          deterministic_diff: { lexical_similarity_percent: 88 },
        },
      },
    });

    const { unmount } = render(
      <MemoryRouter initialEntries={['/app/document-ai/doc-ocr']}>
        <Routes>
          <Route path="/app/document-ai/:documentId" element={<DocumentAIPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText(/OCR is not enabled/i)).toBeInTheDocument();
    unmount();

    render(
      <MemoryRouter initialEntries={['/app/document-ai/doc-a/chat']}>
        <Routes>
          <Route
            path="/app/document-ai/:documentId/chat"
            element={<DocumentAIPage initialTab="chat" />}
          />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText(/Not Found in Document/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: /Compare/i }));
    fireEvent.click(screen.getByRole('button', { name: /Compare Documents/i }));
    expect(await screen.findByText(/Refund window changed from 14 to 30 days/i)).toBeInTheDocument();
    expect(screen.getByText(/does not constitute legal advice/i)).toBeInTheDocument();
  });

  it('handles Voice-to-Email unsupported fallback, mocked SpeechRecognition, privacy disclosure, and Compose handoff without auto-send', async () => {
    voiceEmailService.getLanguages.mockResolvedValue({
      data: {
        languages: DEFAULT_VOICE_LANGUAGES,
        server_transcription: {
          enabled: false,
          configured: false,
          model: 'gemini-3.5-transcribe',
          max_audio_mb: 10,
          persists_audio: false,
        },
        privacy_disclosure: VOICE_PRIVACY_DISCLOSURE,
      },
    });
    voiceEmailService.generateEmailFromTranscript.mockResolvedValue({
      data: {
        draft: {
          subject: 'Leave Request for Friday',
          body_text: 'Hi Manager,\n\nI would like to request leave this Friday.\n\nBest regards,',
          body_html: '<p>Hi Manager,</p><p>I would like to request leave this Friday.</p><p>Best regards,</p>',
          auto_sent: false,
          missing_details: ['Exact date for Friday'],
        },
      },
    });

    // 1. Unsupported browser shows honest fallback & privacy disclosure
    const { unmount } = render(
      <MemoryRouter initialEntries={['/app/voice-email']}>
        <Routes>
          <Route path="/app/voice-email" element={<VoiceEmailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText(/Browser Speech Recognition Unavailable/i)).toBeInTheDocument();
    expect(screen.getByText(/browser vendor’s cloud speech service/i)).toBeInTheDocument();
    expect(screen.getByRole('option', { name: /Telugu/i })).toBeInTheDocument();
    expect(screen.getByRole('option', { name: /Hindi/i })).toBeInTheDocument();

    // Empty transcript validation
    fireEvent.click(screen.getByRole('button', { name: /Generate Email Draft/i }));
    expect(await screen.findByText(/at least 5 characters/i)).toBeInTheDocument();
    expect(voiceEmailService.generateEmailFromTranscript).not.toHaveBeenCalled();
    unmount();

    // 2. Supported browser with mocked SpeechRecognition + permission denied + handoff
    let lastInstance = null;
    class MockSpeechRecognition {
      constructor() {
        lastInstance = this;
        this.lang = 'en-US';
        this.continuous = false;
        this.interimResults = false;
      }
      start() {
        this.onstart?.();
      }
      stop() {
        this.onend?.();
      }
    }
    window.SpeechRecognition = MockSpeechRecognition;

    render(
      <MemoryRouter initialEntries={['/app/voice-email']}>
        <Routes>
          <Route path="/app/voice-email" element={<VoiceEmailPage />} />
          <Route path="/app/email/compose" element={<ComposeStateProbe />} />
        </Routes>
      </MemoryRouter>,
    );

    const startBtn = await screen.findByRole('button', { name: /Start Recording/i });
    fireEvent.click(startBtn);
    expect(lastInstance).not.toBeNull();

    // Emit interim + final transcript
    act(() => {
      lastInstance.onresult({
        resultIndex: 0,
        results: [
          Object.assign([{ transcript: 'Requesting leave this Friday' }], { isFinal: true }),
          Object.assign([{ transcript: 'due to family event' }], { isFinal: false }),
        ],
      });
    });

    expect(screen.getByDisplayValue(/Requesting leave this Friday/i)).toBeInTheDocument();
    expect(screen.getByText(/due to family event/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Stop/i }));

    // Generate email draft and hand off to Compose
    fireEvent.click(screen.getByRole('button', { name: /Generate Email Draft/i }));
    expect(await screen.findByText('Leave Request for Friday')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Insert into Compose/i }));
    expect(await screen.findByTestId('compose-probe')).toBeInTheDocument();
    expect(screen.getByTestId('probe-subject')).toHaveTextContent('Leave Request for Friday');
    expect(screen.getByTestId('probe-text')).toHaveTextContent('request leave this Friday');
  });

  it('surfaces microphone permission denied cleanly', async () => {
    voiceEmailService.getLanguages.mockResolvedValue({
      data: {
        languages: DEFAULT_VOICE_LANGUAGES,
        server_transcription: { enabled: false },
        privacy_disclosure: VOICE_PRIVACY_DISCLOSURE,
      },
    });

    let lastInstance = null;
    class DeniedSpeechRecognition {
      constructor() {
        lastInstance = this;
      }
      start() {
        this.onerror?.({ error: 'not-allowed' });
      }
      stop() {}
    }
    window.SpeechRecognition = DeniedSpeechRecognition;

    render(
      <MemoryRouter initialEntries={['/app/voice-email']}>
        <Routes>
          <Route path="/app/voice-email" element={<VoiceEmailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.click(await screen.findByRole('button', { name: /Start Recording/i }));
    expect(lastInstance).not.toBeNull();
    expect(await screen.findByText(/Microphone permission was denied/i)).toBeInTheDocument();
  });
});
