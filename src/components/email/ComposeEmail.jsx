import { useCallback, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  BookmarkPlus,
  CalendarClock,
  Check,
  CheckCircle2,
  Eye,
  History,
  Info,
  Languages,
  LayoutTemplate,
  ListChecks,
  Loader2,
  Maximize2,
  Minimize2,
  PenSquare,
  Reply,
  Save,
  ShieldCheck,
  Sparkles,
  Trash2,
  Type,
  Wand2,
  X,
} from 'lucide-react';
import { Button, Dialog, Modal } from '@/components/ui';
import RecipientInput from '@/components/email/RecipientInput';
import RichTextEditor from '@/components/email/RichTextEditor';
import AttachmentUploader from '@/components/email/AttachmentUploader';
import AttachmentList from '@/components/email/AttachmentList';
import EmailPreview from '@/components/email/EmailPreview';
import ComposeTemplatePickerModal from '@/components/email/ComposeTemplatePickerModal';
import SaveAsTemplateModal from '@/components/email/SaveAsTemplateModal';
import ComposeVersionHistoryModal from '@/components/email/ComposeVersionHistoryModal';
import EmailGeneratorPanel from '@/components/ai/EmailGeneratorPanel';
import AIWritingWorkspace from '@/components/ai/AIWritingWorkspace';
import SmartReplyPanel from '@/components/ai/SmartReplyPanel';
import EmailSummarizer from '@/components/ai/EmailSummarizer';
import EmailTranslator from '@/components/ai/EmailTranslator';
import SubjectGenerator from '@/components/ai/SubjectGenerator';
import GmailSendButton from '@/components/gmail/GmailSendButton';
import SendAuthorizationDialog from '@/components/gmail/SendAuthorizationDialog';
import SendConfirmationDialog from '@/components/gmail/SendConfirmationDialog';
import SendProgress from '@/components/gmail/SendProgress';
import SendResultDialog from '@/components/gmail/SendResultDialog';
import SendErrorState from '@/components/gmail/SendErrorState';
import ScheduleSendModal from '@/components/scheduling/ScheduleSendModal';
import { useDraftAutosave } from '@/hooks/useDraftAutosave';
import { useGmailSend } from '@/hooks/useGmailSend';
import { useAuth } from '@/hooks/useAuth';
import { useToast } from '@/hooks/useToast';
import { emailService } from '@/services/emailService';
import { createDraftVersionCheckpoint } from '@/services/emailVersionService';
import {
  estimateOutgoingMimeBytes,
  formatMimeBytes,
  resolveCrossFieldDuplicateRecipients,
} from '@/constants/gmailSend';
import {
  MAX_SUBJECT_LENGTH,
  formatDraftTimestamp,
  validateDraftFields,
} from '@/utils/emailValidation';
import {
  countWordsAndChars,
  extractPlainText,
  sanitizeEmailHtml,
} from '@/utils/sanitizeEmailContent';
import { cn } from '@/utils/cn';

/**
 * Complete Email Composition Surface with recipient chips, CC/BCC toggles,
 * rich text formatting, validated file attachments, debounced autosave,
 * live preview modal, expand/collapse toggle, and discard confirmation.
 */
export default function ComposeEmail({
  initialDraft = null,
  initialSubject = '',
  initialBodyHtml = '',
  initialBodyText = '',
  initialSourceTemplateId = null,
  oauthStatusParam = '',
  oauthErrorParam = '',
  onClearOAuthParams = null,
  onViewSentHistory = null,
  onComposeNew = null,
  onDraftSaved = null,
  onDraftDeleted = null,
  onClose = null,
  expanded: controlledExpanded,
  onToggleExpand = null,
}) {
  const { user } = useAuth();
  const { showToast } = useToast();
  const editorRef = useRef(null);

  const defaultFrom = initialDraft?.from_email || user?.email || '';
  const resolvedInitialHtml = sanitizeEmailHtml(
    initialDraft?.body_html || initialBodyHtml || '',
  );
  const resolvedInitialText =
    initialDraft?.body_text ??
    (initialBodyText || extractPlainText(resolvedInitialHtml));

  const [draftId, setDraftId] = useState(initialDraft?.id || null);
  const [sourceTemplateId, setSourceTemplateId] = useState(
    initialDraft?.source_template_id || initialSourceTemplateId || null,
  );
  const [fromEmail, setFromEmail] = useState(defaultFrom);
  const [toRecipients, setToRecipients] = useState(initialDraft?.to_recipients || []);
  const [ccRecipients, setCcRecipients] = useState(initialDraft?.cc_recipients || []);
  const [bccRecipients, setBccRecipients] = useState(initialDraft?.bcc_recipients || []);
  const [showCc, setShowCc] = useState((initialDraft?.cc_recipients || []).length > 0);
  const [showBcc, setShowBcc] = useState((initialDraft?.bcc_recipients || []).length > 0);
  const [subject, setSubject] = useState(initialDraft?.subject || initialSubject || '');
  const [status, setStatus] = useState(initialDraft?.status || 'draft');
  const [isStarred, setIsStarred] = useState(Boolean(initialDraft?.is_starred));
  const [bodyHtml, setBodyHtml] = useState(resolvedInitialHtml);
  const [bodyText, setBodyText] = useState(resolvedInitialText);
  const [attachments, setAttachments] = useState(initialDraft?.attachments || []);
  const [createdAt, setCreatedAt] = useState(initialDraft?.created_at || null);
  const [updatedAt, setUpdatedAt] = useState(initialDraft?.updated_at || null);

  const [fieldErrors, setFieldErrors] = useState({});
  const [manualSaving, setManualSaving] = useState(false);
  const [removingAttachmentId, setRemovingAttachmentId] = useState(null);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [aiGeneratorOpen, setAiGeneratorOpen] = useState(false);
  const [aiWritingOpen, setAiWritingOpen] = useState(false);
  const [aiWritingInitialTool, setAiWritingInitialTool] = useState('rewrite');
  const [aiWritingScope, setAiWritingScope] = useState('full_body');
  const [aiWritingSelectionRange, setAiWritingSelectionRange] = useState(null);
  const [aiWritingInitialText, setAiWritingInitialText] = useState('');
  const [smartReplyOpen, setSmartReplyOpen] = useState(false);
  const [summarizerOpen, setSummarizerOpen] = useState(false);
  const [translatorOpen, setTranslatorOpen] = useState(false);
  const [subjectGenOpen, setSubjectGenOpen] = useState(false);
  const [templatePickerOpen, setTemplatePickerOpen] = useState(false);
  const [saveTemplateOpen, setSaveTemplateOpen] = useState(false);
  const [versionsOpen, setVersionsOpen] = useState(false);
  const [pendingTemplateReplace, setPendingTemplateReplace] = useState(null);
  const [bodyRevision, setBodyRevision] = useState(0);
  const [subjectRevision, setSubjectRevision] = useState(0);
  const [discardDialogOpen, setDiscardDialogOpen] = useState(false);
  const [discarding, setDiscarding] = useState(false);
  const [localExpanded, setLocalExpanded] = useState(false);
  const [localSendError, setLocalSendError] = useState(null);

  const isExpanded =
    typeof controlledExpanded === 'boolean' ? controlledExpanded : localExpanded;

  const handleToggleExpand = () => {
    if (typeof onToggleExpand === 'function') {
      onToggleExpand();
    } else {
      setLocalExpanded((prev) => !prev);
    }
  };

  const [scheduleModalOpen, setScheduleModalOpen] = useState(false);
  const [lastScheduledNotice, setLastScheduledNotice] = useState(null);

  const handleSendAccepted = useCallback(() => {
    setStatus('sent');
    setLocalSendError(null);
  }, []);

  const {
    readiness,
    limits,
    oauthBanner,
    dismissOauthBanner,
    authorizing,
    authDialogOpen,
    setAuthDialogOpen,
    authDialogReason,
    startAuthorization,
    previewLoading,
    previewData,
    confirmOpen,
    closeConfirmDialog,
    requestSendPreview,
    confirmSend,
    isSending,
    sendError,
    clearSendError,
    lastAttempt,
    resultDialogOpen,
    resultMessage,
    closeResultDialog,
    reconciling,
    reconciliationMessage,
    reconcileLastAttempt,
  } = useGmailSend({
    draftId,
    oauthStatusParam,
    oauthErrorParam,
    onClearOAuthParams,
    onSendAccepted: handleSendAccepted,
  });

  const hasVerifiedGmail = Boolean(readiness?.connected && readiness?.google_email);
  const effectiveFromEmail = hasVerifiedGmail ? readiness.google_email : fromEmail;

  const duplicateResolution = useMemo(
    () => resolveCrossFieldDuplicateRecipients(toRecipients, ccRecipients, bccRecipients),
    [toRecipients, ccRecipients, bccRecipients],
  );

  const mimeEstimate = useMemo(
    () => estimateOutgoingMimeBytes({ bodyText, bodyHtml, attachments }),
    [bodyText, bodyHtml, attachments],
  );
  const maxRawMessageBytes = limits?.max_raw_message_bytes || 25 * 1024 * 1024;
  const mimeUsageRatio =
    maxRawMessageBytes > 0 ? mimeEstimate.estimatedMimeBytes / maxRawMessageBytes : 0;

  const editableDraftStatus = status === 'sent' ? 'draft' : status;

  const draftPayload = useMemo(
    () => ({
      from_email: effectiveFromEmail,
      to_recipients: toRecipients,
      cc_recipients: ccRecipients,
      bcc_recipients: bccRecipients,
      subject,
      body_html: bodyHtml,
      body_text: bodyText,
      status: editableDraftStatus,
      is_starred: isStarred,
      ...(sourceTemplateId ? { source_template_id: sourceTemplateId, source_type: 'template' } : {}),
    }),
    [
      effectiveFromEmail,
      toRecipients,
      ccRecipients,
      bccRecipients,
      subject,
      bodyHtml,
      bodyText,
      editableDraftStatus,
      isStarred,
      sourceTemplateId,
    ],
  );

  const handleAutosaveSuccess = useCallback(
    (savedDraft) => {
      if (!savedDraft) return;
      if (savedDraft.id) setDraftId(savedDraft.id);
      if (savedDraft.created_at) setCreatedAt(savedDraft.created_at);
      if (savedDraft.updated_at) setUpdatedAt(savedDraft.updated_at);
      if (Array.isArray(savedDraft.attachments)) {
        setAttachments(savedDraft.attachments);
      }
      onDraftSaved?.(savedDraft);
    },
    [onDraftSaved],
  );

  const { saveStatus, lastSavedAt, saveError, saveNow } = useDraftAutosave({
    draftId,
    payload: draftPayload,
    enabled: status !== 'sent' && !isSending,
    delayMs: 1200,
    onSaved: handleAutosaveSuccess,
  });

  const handleInitiateSend = useCallback(
    async ({ retriedFromAttemptId = null } = {}) => {
      setLocalSendError(null);
      clearSendError();

      if (duplicateResolution.recipient_count === 0) {
        const msg = 'Add at least one recipient (To, CC, or BCC) before sending.';
        setFieldErrors((prev) => ({ ...prev, to_recipients: msg }));
        setLocalSendError({ code: 'missing_recipients', message: msg, retryable: false });
        return;
      }

      const validationErrors = validateDraftFields({
        fromEmail: effectiveFromEmail,
        toRecipients,
        ccRecipients,
        bccRecipients,
        subject,
        status: 'draft',
      });
      if (Object.keys(validationErrors).length > 0) {
        setFieldErrors(validationErrors);
        setLocalSendError({
          code: 'validation_error',
          message: Object.values(validationErrors)[0],
          retryable: false,
        });
        return;
      }

      const plainFromHtml = extractPlainText(sanitizeEmailHtml(bodyHtml || '')).trim();
      const hasBodyContent = Boolean((bodyText || '').trim() || plainFromHtml);
      if (!hasBodyContent && attachments.length === 0) {
        const msg = 'Write an email body or attach at least one file before sending.';
        setLocalSendError({ code: 'empty_body', message: msg, retryable: false });
        return;
      }

      if (mimeEstimate.estimatedMimeBytes > maxRawMessageBytes) {
        const msg = `Total encoded message size (${formatMimeBytes(mimeEstimate.estimatedMimeBytes)}) exceeds Gmail’s ${formatMimeBytes(maxRawMessageBytes)} limit after attachment encoding. Remove or compress attachments and try again.`;
        setLocalSendError({ code: 'gmail_message_too_large', message: msg, retryable: false });
        return;
      }

      setFieldErrors({});

      let activeDraftId = draftId;
      if (activeDraftId && saveStatus === 'dirty' && status !== 'sent') {
        try {
          const saved = await saveNow({ force: true });
          if (saved?.id) activeDraftId = saved.id;
        } catch {
          // Proceed with live composer payload so send preview can still run cleanly
        }
      }

      const composePayload = {
        draft_id: activeDraftId || null,
        from_email: effectiveFromEmail,
        to_recipients: toRecipients,
        cc_recipients: ccRecipients,
        bcc_recipients: bccRecipients,
        subject,
        body_html: bodyHtml,
        body_text: bodyText,
        attachment_ids: attachments.map((att) => att?.id).filter(Boolean),
      };

      await requestSendPreview(composePayload, { retriedFromAttemptId });
    },
    [
      attachments,
      bccRecipients,
      bodyHtml,
      bodyText,
      ccRecipients,
      clearSendError,
      draftId,
      duplicateResolution.recipient_count,
      effectiveFromEmail,
      maxRawMessageBytes,
      mimeEstimate.estimatedMimeBytes,
      requestSendPreview,
      saveNow,
      saveStatus,
      status,
      subject,
      toRecipients,
    ],
  );

  const handleAuthorizeGmailSend = useCallback(
    async (mode = 'authorize_gmail_send') => {
      await startAuthorization({
        mode,
        targetDraftId: draftId,
        ensureDraftSaved: async () => {
          if (status === 'sent') return null;
          return saveNow({ force: true });
        },
      });
    },
    [draftId, saveNow, startAuthorization, status],
  );

  const handleManualSave = async () => {
    const errors = validateDraftFields({
      fromEmail: effectiveFromEmail,
      toRecipients,
      ccRecipients,
      bccRecipients,
      subject,
      status: editableDraftStatus,
    });
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      showToast({
        title: 'Please check draft fields',
        description: Object.values(errors)[0],
        variant: 'error',
      });
      return;
    }

    setFieldErrors({});
    setManualSaving(true);
    try {
      const saved = await saveNow({ force: true });
      if (saved) {
        showToast({
          title: 'Draft saved',
          description: 'Your local email draft has been saved securely.',
          variant: 'success',
          duration: 2400,
        });
      }
    } catch (err) {
      showToast({
        title: 'Save failed',
        description: err?.message || 'Unable to save draft. Please try again.',
        variant: 'error',
      });
    } finally {
      setManualSaving(false);
    }
  };

  const handleUploadAttachment = async (file, onProgress) => {
    let targetDraftId = draftId;
    if (!targetDraftId) {
      const created = await saveNow({ force: true });
      targetDraftId = created?.id;
    }
    if (!targetDraftId) {
      throw new Error('Could not initialize draft before uploading attachment.');
    }

    const response = await emailService.uploadAttachment(targetDraftId, file, {
      onUploadProgress: onProgress,
    });
    const uploaded = response?.data?.attachment;
    if (uploaded) {
      setAttachments((prev) => {
        const next = [...prev, uploaded];
        onDraftSaved?.({
          id: targetDraftId,
          ...draftPayload,
          attachments: next,
          attachment_count: next.length,
          created_at: createdAt || new Date().toISOString(),
          updated_at: new Date().toISOString(),
        });
        return next;
      });
      showToast({
        title: 'Attachment added',
        description: `${uploaded.original_filename} attached to draft.`,
        variant: 'success',
        duration: 2200,
      });
    }
    return uploaded;
  };

  const handleRemoveAttachment = async (attachment) => {
    setRemovingAttachmentId(attachment.id);
    try {
      await emailService.deleteAttachment(attachment.id);
      setAttachments((prev) => {
        const next = prev.filter((item) => item.id !== attachment.id);
        if (draftId) {
          onDraftSaved?.({
            id: draftId,
            ...draftPayload,
            attachments: next,
            attachment_count: next.length,
            created_at: createdAt,
            updated_at: new Date().toISOString(),
          });
        }
        return next;
      });
    } catch (err) {
      showToast({
        title: 'Remove failed',
        description: err?.message || 'Could not remove attachment.',
        variant: 'error',
      });
    } finally {
      setRemovingAttachmentId(null);
    }
  };

  const handleConfirmDiscard = async () => {
    setDiscarding(true);
    try {
      if (draftId) {
        await emailService.deleteDraft(draftId);
        onDraftDeleted?.(draftId);
      }
      setDiscardDialogOpen(false);
      showToast({
        title: 'Draft discarded',
        description: 'The email draft has been permanently deleted.',
        variant: 'info',
        duration: 2400,
      });
      if (typeof onClose === 'function') {
        onClose();
      } else {
        setDraftId(null);
        setToRecipients([]);
        setCcRecipients([]);
        setBccRecipients([]);
        setSubject('');
        setBodyHtml('');
        setBodyText('');
        setAttachments([]);
        setStatus('draft');
        setIsStarred(false);
        setCreatedAt(null);
        setUpdatedAt(null);
      }
    } catch (err) {
      showToast({
        title: 'Discard failed',
        description: err?.message || 'Unable to delete this draft.',
        variant: 'error',
      });
    } finally {
      setDiscarding(false);
    }
  };

  const handleReplaceWithGenerated = useCallback(
    (variation) => {
      if (!variation?.body_html) return;
      const safeHtml = sanitizeEmailHtml(variation.body_html);
      const safeText = variation.body_text || extractPlainText(safeHtml);
      const handledByEditor = editorRef.current?.replaceContent?.(safeHtml);
      if (!handledByEditor) {
        setBodyHtml(safeHtml);
        setBodyText(safeText);
      }
      setAiGeneratorOpen(false);
      showToast({
        title: 'AI email inserted',
        description: 'Your email body was updated. Subject line and attachments remain unchanged.',
        variant: 'success',
        duration: 2400,
      });
    },
    [showToast],
  );

  const handleInsertGeneratedAtCursor = useCallback(
    (variation) => {
      if (!variation?.body_html) return;
      const safeHtml = sanitizeEmailHtml(variation.body_html);
      const handledByEditor = editorRef.current?.insertAtCursor?.(safeHtml);
      if (!handledByEditor) {
        const combinedHtml = sanitizeEmailHtml(`${bodyHtml || ''}${safeHtml}`);
        setBodyHtml(combinedHtml);
        setBodyText(extractPlainText(combinedHtml));
      }
      setAiGeneratorOpen(false);
      showToast({
        title: 'AI content inserted at cursor',
        description: 'Review and edit your draft before saving.',
        variant: 'success',
        duration: 2400,
      });
    },
    [bodyHtml, showToast],
  );

  const handleOpenAIWriting = useCallback(
    (tool = 'rewrite') => {
      const selection = editorRef.current?.getSelectionInfo?.();
      if (selection?.hasSelection && selection.text) {
        setAiWritingScope('selection');
        setAiWritingSelectionRange({ from: selection.from, to: selection.to });
        setAiWritingInitialText(selection.text);
      } else {
        setAiWritingScope('full_body');
        setAiWritingSelectionRange(null);
        setAiWritingInitialText(bodyText || '');
      }
      setAiWritingInitialTool(tool);
      setAiWritingOpen(true);
    },
    [bodyText],
  );

  const handleSwitchWritingToFullBody = useCallback(() => {
    setAiWritingScope('full_body');
    setAiWritingSelectionRange(null);
    setAiWritingInitialText(bodyText || '');
  }, [bodyText]);

  const handleReplaceWithImproved = useCallback(
    (result) => {
      if (!result?.improved_html) return;
      const safeHtml = sanitizeEmailHtml(result.improved_html);
      const safeText = result.improved_text || extractPlainText(safeHtml);
      let handled = false;

      if (aiWritingScope === 'selection' && aiWritingSelectionRange) {
        handled = Boolean(
          editorRef.current?.replaceSelection?.(safeHtml, aiWritingSelectionRange),
        );
      }

      if (!handled) {
        handled = Boolean(editorRef.current?.replaceContent?.(safeHtml));
      }

      if (!handled) {
        setBodyHtml(safeHtml);
        setBodyText(safeText);
        setBodyRevision((prev) => prev + 1);
      }

      setAiWritingOpen(false);
      showToast({
        title:
          aiWritingScope === 'selection'
            ? 'Selected text improved'
            : 'Email body improved',
        description:
          'Your draft body was updated. Subject line, recipients, draft ID, and attachments remain unchanged.',
        variant: 'success',
        duration: 2400,
      });
    },
    [aiWritingScope, aiWritingSelectionRange, showToast],
  );

  const handleInsertImproved = useCallback(
    (result) => {
      if (!result?.improved_html) return;
      const safeHtml = sanitizeEmailHtml(result.improved_html);
      const handledByEditor = editorRef.current?.insertAtCursor?.(safeHtml);
      if (!handledByEditor) {
        const combinedHtml = sanitizeEmailHtml(`${bodyHtml || ''}${safeHtml}`);
        setBodyHtml(combinedHtml);
        setBodyText(extractPlainText(combinedHtml));
        setBodyRevision((prev) => prev + 1);
      }
      setAiWritingOpen(false);
      showToast({
        title: 'Improved content inserted',
        description: 'Review your updated draft before saving.',
        variant: 'success',
        duration: 2400,
      });
    },
    [bodyHtml, showToast],
  );

  // Phase 12 Compose Email handlers (Smart Reply, Summarizer, Translator, Subject Generator)
  const insertSafeHtmlIntoEditor = useCallback(
    (rawHtml, fallbackText = '', toastTitle = 'Content inserted') => {
      if (!rawHtml) return;
      const safeHtml = sanitizeEmailHtml(rawHtml);
      const handledByEditor = editorRef.current?.insertAtCursor?.(safeHtml);
      if (!handledByEditor) {
        const combinedHtml = sanitizeEmailHtml(`${bodyHtml || ''}${safeHtml}`);
        setBodyHtml(combinedHtml);
        setBodyText(extractPlainText(combinedHtml) || fallbackText);
        setBodyRevision((prev) => prev + 1);
      }
      showToast({
        title: toastTitle,
        description: 'Draft body updated. Subject line, recipients, draft ID, and attachments remain unchanged.',
        variant: 'success',
        duration: 2400,
      });
    },
    [bodyHtml, showToast],
  );

  const replaceSafeHtmlInEditor = useCallback(
    (rawHtml, fallbackText = '', toastTitle = 'Draft body replaced') => {
      if (!rawHtml) return;
      const safeHtml = sanitizeEmailHtml(rawHtml);
      const handledByEditor = editorRef.current?.replaceContent?.(safeHtml);
      if (!handledByEditor) {
        setBodyHtml(safeHtml);
        setBodyText(fallbackText || extractPlainText(safeHtml));
        setBodyRevision((prev) => prev + 1);
      }
      showToast({
        title: toastTitle,
        description: 'Draft body updated. Subject line, recipients, draft ID, and attachments remain unchanged.',
        variant: 'success',
        duration: 2400,
      });
    },
    [showToast],
  );

  const handleInsertSmartReply = useCallback(
    (reply) => {
      insertSafeHtmlIntoEditor(reply?.body_html, reply?.body_text, 'Smart Reply inserted');
      setSmartReplyOpen(false);
    },
    [insertSafeHtmlIntoEditor],
  );

  const handleReplaceWithSmartReply = useCallback(
    (reply) => {
      replaceSafeHtmlInEditor(reply?.body_html, reply?.body_text, 'Draft replaced with Smart Reply');
      setSmartReplyOpen(false);
    },
    [replaceSafeHtmlInEditor],
  );

  const handleInsertSummary = useCallback(
    (summaryResult) => {
      insertSafeHtmlIntoEditor(
        summaryResult?.summary_html,
        summaryResult?.summary,
        'Summary inserted',
      );
      setSummarizerOpen(false);
    },
    [insertSafeHtmlIntoEditor],
  );

  const handleInsertTranslation = useCallback(
    (trResult) => {
      insertSafeHtmlIntoEditor(
        trResult?.translated_html,
        trResult?.translated_text,
        'Translation inserted',
      );
      setTranslatorOpen(false);
    },
    [insertSafeHtmlIntoEditor],
  );

  const handleReplaceWithTranslation = useCallback(
    (trResult) => {
      replaceSafeHtmlInEditor(
        trResult?.translated_html,
        trResult?.translated_text,
        'Draft body replaced with translation',
      );
      setTranslatorOpen(false);
    },
    [replaceSafeHtmlInEditor],
  );

  const handleApplyGeneratedSubject = useCallback(
    (suggestion) => {
      if (!suggestion?.text) return;
      setSubject(suggestion.text);
      setSubjectRevision((prev) => prev + 1);
      if (fieldErrors.subject) {
        setFieldErrors((prev) => ({ ...prev, subject: '' }));
      }
      setSubjectGenOpen(false);
      showToast({
        title: 'Subject updated',
        description: 'Only the subject field was updated. Your email body and attachments remain unchanged.',
        variant: 'success',
        duration: 2400,
      });
    },
    [fieldErrors.subject, showToast],
  );

  // Phase 13 Compose Email handlers (Templates & Draft Versions)
  const snapshotBeforeReplace = useCallback(
    async (changeSource, changeDescription) => {
      if (!draftId || (!subject.trim() && !bodyText.trim())) return;
      try {
        await createDraftVersionCheckpoint(draftId, {
          changeSource,
          changeDescription,
        });
      } catch {
        // Non-blocking safeguard snapshot
      }
    },
    [draftId, subject, bodyText],
  );

  const applyTemplateReplacement = useCallback(
    async ({ template, renderedSubject, renderedBodyHtml, renderedBodyText }) => {
      await snapshotBeforeReplace(
        'before_template_apply',
        `Before applying template "${template?.name || 'Template'}"`,
      );
      if (renderedSubject !== undefined && renderedSubject !== '') {
        setSubject(renderedSubject);
        setSubjectRevision((prev) => prev + 1);
      }
      const safeHtml = sanitizeEmailHtml(renderedBodyHtml || '');
      const handledByEditor = editorRef.current?.replaceContent?.(safeHtml);
      if (!handledByEditor) {
        setBodyHtml(safeHtml);
        setBodyText(renderedBodyText || extractPlainText(safeHtml));
        setBodyRevision((prev) => prev + 1);
      }
      if (template?.id) setSourceTemplateId(template.id);
      showToast({
        title: 'Template applied',
        description: `Applied "${template?.name || 'Template'}". Recipients, draft ID, and attachments remain preserved.`,
        variant: 'success',
        duration: 2600,
      });
    },
    [snapshotBeforeReplace, showToast],
  );

  const handleInsertTemplateAtCursor = useCallback(
    ({ template, renderedSubject, renderedBodyHtml, renderedBodyText }) => {
      if (!subject.trim() && renderedSubject) {
        setSubject(renderedSubject);
        setSubjectRevision((prev) => prev + 1);
      }
      insertSafeHtmlIntoEditor(
        renderedBodyHtml || '',
        renderedBodyText || '',
        `Inserted "${template?.name || 'Template'}" at cursor`,
      );
      if (template?.id) setSourceTemplateId(template.id);
    },
    [subject, insertSafeHtmlIntoEditor],
  );

  const handleRequestReplaceWithTemplate = useCallback(
    (payload) => {
      if (subject.trim() || bodyText.trim()) {
        setPendingTemplateReplace(payload);
      } else {
        applyTemplateReplacement(payload);
      }
    },
    [subject, bodyText, applyTemplateReplacement],
  );

  const handleVersionRestoredInCompose = useCallback(
    (restoreResponse) => {
      const restoredDraft = restoreResponse?.draft;
      if (!restoredDraft) return;
      const safeHtml = sanitizeEmailHtml(restoredDraft.body_html || '');
      setSubject(restoredDraft.subject || '');
      setSubjectRevision((prev) => prev + 1);
      const handledByEditor = editorRef.current?.replaceContent?.(safeHtml);
      if (!handledByEditor) {
        setBodyHtml(safeHtml);
        setBodyText(restoredDraft.body_text || extractPlainText(safeHtml));
        setBodyRevision((prev) => prev + 1);
      }
      if (restoredDraft.updated_at) setUpdatedAt(restoredDraft.updated_at);
      onDraftSaved?.(restoredDraft);
    },
    [onDraftSaved],
  );

  const { wordCount, characterCount } = countWordsAndChars(bodyText);

  const previewDraft = {
    id: draftId || 'preview',
    from_email: effectiveFromEmail,
    to_recipients: toRecipients,
    cc_recipients: ccRecipients,
    bcc_recipients: bccRecipients,
    subject,
    body_html: bodyHtml,
    body_text: bodyText,
    word_count: wordCount,
    character_count: characterCount,
    status,
    is_starred: isStarred,
    attachments,
    created_at: createdAt,
    updated_at: updatedAt || lastSavedAt,
  };

  return (
    <section
      aria-label="Email composer"
      className={cn(
        'flex flex-col overflow-hidden rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)]',
        isExpanded && 'ring-1 ring-[var(--color-border-strong)]',
      )}
    >
      {/* Top Composer Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-4 py-2.5">
        <div className="flex min-w-0 items-center gap-2.5">
          <h2 className="truncate text-sm font-semibold text-[var(--color-text-primary)]">
            {draftId ? 'Edit Draft' : 'New Message'}
          </h2>

          {/* Autosave status text */}
          <span
            data-testid="autosave-status"
            aria-live="polite"
            className="inline-flex items-center gap-1.5 text-xs text-[var(--color-text-muted)]"
          >
            {saveStatus === 'saving' && (
              <>
                <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" />
                <span>Saving...</span>
              </>
            )}
            {saveStatus === 'saved' && (
              <>
                <Check className="h-3 w-3 text-[var(--color-success-text)]" aria-hidden="true" />
                <span>Saved{lastSavedAt ? ` · ${formatDraftTimestamp(lastSavedAt)}` : ''}</span>
              </>
            )}
            {saveStatus === 'dirty' && <span>Unsaved changes</span>}
            {saveStatus === 'error' && (
              <button
                type="button"
                onClick={handleManualSave}
                className="inline-flex items-center gap-1 font-medium text-[var(--color-error-text)] hover:underline"
              >
                <AlertCircle className="h-3 w-3" aria-hidden="true" />
                <span>Save failed · Retry</span>
              </button>
            )}
          </span>
        </div>

        <div className="flex items-center gap-1.5">
          <label htmlFor="compose-draft-status" className="sr-only">
            Draft status
          </label>
          <select
            id="compose-draft-status"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              if (fieldErrors.to_recipients || fieldErrors.subject) {
                setFieldErrors({});
              }
            }}
            className="h-7 rounded-[var(--radius-sm)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2 text-xs text-[var(--color-text-primary)] focus:border-[var(--color-primary)] focus:outline-none"
          >
            <option value="draft">Status: Draft</option>
            <option value="ready">Status: Ready</option>
            <option value="archived">Status: Archived</option>
            {status === 'sent' && (
              <option value="sent" disabled>
                Status: Accepted by Gmail
              </option>
            )}
          </select>

          <button
            type="button"
            onClick={handleToggleExpand}
            aria-label={isExpanded ? 'Collapse editor' : 'Expand editor'}
            title={isExpanded ? 'Collapse editor' : 'Expand editor'}
            className="inline-flex h-7 w-7 items-center justify-center rounded-[var(--radius-sm)] text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
          >
            {isExpanded ? (
              <Minimize2 className="h-3.5 w-3.5" strokeWidth={1.75} />
            ) : (
              <Maximize2 className="h-3.5 w-3.5" strokeWidth={1.75} />
            )}
          </button>

          {typeof onClose === 'function' && (
            <button
              type="button"
              onClick={onClose}
              aria-label="Close editor"
              title="Close editor"
              className="inline-flex h-7 w-7 items-center justify-center rounded-[var(--radius-sm)] text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]"
            >
              <X className="h-4 w-4" strokeWidth={1.75} />
            </button>
          )}
        </div>
      </div>

      {oauthBanner && (
        <div
          role={oauthBanner.variant === 'error' ? 'alert' : 'status'}
          data-testid="compose-oauth-banner"
          className={cn(
            'flex items-start justify-between gap-3 border-b px-4 py-2.5 text-xs',
            oauthBanner.variant === 'success' &&
              'border-[var(--color-success-border)] bg-[var(--color-success-soft)] text-[var(--color-success-text)]',
            oauthBanner.variant === 'info' &&
              'border-[var(--color-border)] bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]',
            oauthBanner.variant === 'warning' &&
              'border-amber-300 bg-amber-50 text-amber-950',
            oauthBanner.variant === 'error' &&
              'border-[var(--color-error-border)] bg-[var(--color-error-soft)] text-[var(--color-error-text)]',
          )}
        >
          <div className="flex min-w-0 flex-1 items-start gap-2">
            {oauthBanner.variant === 'success' ? (
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            ) : oauthBanner.variant === 'warning' ? (
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            ) : (
              <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            )}
            <div className="min-w-0 space-y-0.5">
              <p className="font-semibold">{oauthBanner.title}</p>
              <p>{oauthBanner.description}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={dismissOauthBanner}
            aria-label="Dismiss authorization notice"
            className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-[var(--radius-sm)] hover:bg-black/5"
          >
            <X className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      )}

      {status === 'sent' && !isSending && (
        <div
          role="status"
          data-testid="compose-sent-banner"
          className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--color-success-border)] bg-[var(--color-success-soft)] px-4 py-2 text-xs text-[var(--color-success-text)]"
        >
          <span className="inline-flex items-center gap-1.5 font-medium">
            <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            Accepted by Gmail — snapshot preserved in draft version history.
          </span>
          <div className="flex items-center gap-2">
            {typeof onViewSentHistory === 'function' && (
              <Button
                type="button"
                size="xs"
                variant="outline"
                onClick={onViewSentHistory}
                leftIcon={<History className="h-3 w-3" strokeWidth={1.75} />}
              >
                View Sent History
              </Button>
            )}
            {typeof onComposeNew === 'function' && (
              <Button
                type="button"
                size="xs"
                variant="outline"
                onClick={onComposeNew}
                leftIcon={<PenSquare className="h-3 w-3" strokeWidth={1.75} />}
              >
                Compose New
              </Button>
            )}
          </div>
        </div>
      )}

      <SendProgress visible={isSending} senderEmail={effectiveFromEmail} />

      <SendErrorState
        error={localSendError || sendError}
        onDismiss={() => {
          setLocalSendError(null);
          clearSendError();
        }}
        onRetry={() => handleInitiateSend()}
        onAuthorize={() => setAuthDialogOpen(true)}
      />

      {saveError && saveStatus === 'error' && (
        <div
          role="alert"
          className="border-b border-[var(--color-error-border)] bg-[var(--color-error-soft)] px-4 py-2 text-xs text-[var(--color-error-text)]"
        >
          {saveError}
        </div>
      )}

      {/* Email Header Fields: From, To, CC, BCC, Subject */}
      <div className="bg-[var(--color-surface)]">
        {/* From field */}
        <div className="flex min-h-[42px] items-center gap-2 border-b border-[var(--color-border)] px-3 py-2">
          <label
            htmlFor="compose-from"
            className="w-12 shrink-0 text-xs font-medium text-[var(--color-text-muted)]"
          >
            From
          </label>
          <input
            id="compose-from"
            type="email"
            value={effectiveFromEmail}
            readOnly={hasVerifiedGmail}
            onChange={(e) => {
              if (hasVerifiedGmail) return;
              setFromEmail(e.target.value);
              if (fieldErrors.from_email) {
                setFieldErrors((prev) => ({ ...prev, from_email: '' }));
              }
            }}
            placeholder="you@company.com"
            className={cn(
              'min-w-0 flex-1 bg-transparent text-sm text-[var(--color-text-primary)] placeholder:text-[var(--color-text-muted)] focus:outline-none',
              hasVerifiedGmail && 'cursor-default font-medium',
            )}
          />
          {hasVerifiedGmail ? (
            <span
              data-testid="verified-gmail-sender-indicator"
              className="inline-flex shrink-0 items-center gap-1 text-[11px] font-medium text-[var(--color-success-text)]"
            >
              <ShieldCheck className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
              <span className="hidden sm:inline">Verified Gmail</span>
            </span>
          ) : (
            <span className="hidden text-[11px] text-[var(--color-text-muted)] sm:inline">
              Local draft
            </span>
          )}
        </div>
        {fieldErrors.from_email && (
          <p role="alert" className="px-3 pt-1 text-xs text-[var(--color-error-text)]">
            {fieldErrors.from_email}
          </p>
        )}

        {/* To field with CC / BCC toggles */}
        <RecipientInput
          id="compose-to"
          label="To"
          value={toRecipients}
          onChange={(next) => {
            setToRecipients(next);
            if (fieldErrors.to_recipients) {
              setFieldErrors((prev) => ({ ...prev, to_recipients: '' }));
            }
          }}
          error={fieldErrors.to_recipients}
          placeholder="recipient@company.com"
          rightAddon={
            <div className="flex items-center gap-1">
              <button
                type="button"
                aria-pressed={showCc}
                onClick={() => setShowCc((prev) => !prev)}
                className={cn(
                  'rounded-[var(--radius-sm)] px-1.5 py-0.5 text-xs font-medium transition-colors',
                  showCc
                    ? 'bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                    : 'text-[var(--color-text-muted)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]',
                )}
              >
                CC
              </button>
              <button
                type="button"
                aria-pressed={showBcc}
                onClick={() => setShowBcc((prev) => !prev)}
                className={cn(
                  'rounded-[var(--radius-sm)] px-1.5 py-0.5 text-xs font-medium transition-colors',
                  showBcc
                    ? 'bg-[var(--color-primary-soft)] text-[var(--color-primary-soft-text)]'
                    : 'text-[var(--color-text-muted)] hover:bg-[var(--color-surface-hover)] hover:text-[var(--color-text-primary)]',
                )}
              >
                BCC
              </button>
            </div>
          }
        />

        {showCc && (
          <RecipientInput
            id="compose-cc"
            label="CC"
            value={ccRecipients}
            onChange={(next) => {
              setCcRecipients(next);
              if (fieldErrors.cc_recipients) {
                setFieldErrors((prev) => ({ ...prev, cc_recipients: '' }));
              }
            }}
            error={fieldErrors.cc_recipients}
            placeholder="Add CC recipients"
          />
        )}

        {showBcc && (
          <RecipientInput
            id="compose-bcc"
            label="BCC"
            value={bccRecipients}
            onChange={(next) => {
              setBccRecipients(next);
              if (fieldErrors.bcc_recipients) {
                setFieldErrors((prev) => ({ ...prev, bcc_recipients: '' }));
              }
            }}
            error={fieldErrors.bcc_recipients}
            placeholder="Add BCC recipients"
          />
        )}

        {duplicateResolution.duplicate_notices.length > 0 && (
          <div
            role="status"
            data-testid="duplicate-recipient-notice"
            className="flex items-start gap-2 border-b border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900"
          >
            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-700" aria-hidden="true" />
            <div className="space-y-0.5">
              {duplicateResolution.duplicate_notices.map((notice) => (
                <p key={`${notice.email}-${notice.removed_from}`}>{notice.message}</p>
              ))}
            </div>
          </div>
        )}

        {/* Subject field */}
        <div className="border-b border-[var(--color-border)] px-3 py-2">
          <div className="flex items-center gap-2">
            <label
              htmlFor="compose-subject"
              className="w-12 shrink-0 text-xs font-medium text-[var(--color-text-muted)]"
            >
              Subject
            </label>
            <input
              id="compose-subject"
              type="text"
              maxLength={MAX_SUBJECT_LENGTH}
              value={subject}
              onChange={(e) => {
                setSubject(e.target.value);
                setSubjectRevision((prev) => prev + 1);
                if (fieldErrors.subject) {
                  setFieldErrors((prev) => ({ ...prev, subject: '' }));
                }
              }}
              placeholder="Write a clear email subject"
              className="min-w-0 flex-1 bg-transparent text-sm font-medium text-[var(--color-text-primary)] placeholder:font-normal placeholder:text-[var(--color-text-muted)] focus:outline-none"
            />
            {subject.length > 180 && (
              <span className="shrink-0 text-[11px] text-[var(--color-text-muted)] tabular-nums">
                {subject.length}/{MAX_SUBJECT_LENGTH}
              </span>
            )}
            <Button
              type="button"
              size="sm"
              variant="ghost"
              onClick={() => setSubjectGenOpen(true)}
              leftIcon={<Type className="h-3.5 w-3.5" strokeWidth={1.75} />}
            >
              Generate Subject
            </Button>
          </div>
          {fieldErrors.subject && (
            <p role="alert" className="mt-1 pl-14 text-xs text-[var(--color-error-text)]">
              {fieldErrors.subject}
            </p>
          )}
        </div>
      </div>

      {/* Rich Text Body Editor */}
      <RichTextEditor
        ref={editorRef}
        draftKey={initialDraft?.id || 'new'}
        value={bodyHtml}
        expanded={isExpanded}
        onChange={({ html, text }) => {
          setBodyHtml(html);
          setBodyText(text);
          setBodyRevision((prev) => prev + 1);
        }}
      />

      {/* Attachments area */}
      <div className="space-y-3 border-t border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-3">
        <AttachmentUploader
          existingAttachments={attachments}
          onUploadFile={handleUploadAttachment}
        />
        <AttachmentList
          attachments={attachments}
          onRemove={handleRemoveAttachment}
          removingId={removingAttachmentId}
        />
        {attachments.length > 0 && (
          <div
            data-testid="compose-mime-size-indicator"
            className={cn(
              'flex flex-wrap items-center justify-between gap-2 text-[11px] tabular-nums',
              mimeUsageRatio > 1
                ? 'font-medium text-[var(--color-error-text)]'
                : mimeUsageRatio > 0.85
                  ? 'font-medium text-amber-700'
                  : 'text-[var(--color-text-muted)]',
            )}
          >
            <span>
              Raw attachments: {formatMimeBytes(mimeEstimate.rawAttachmentsBytes)} · Est. encoded
              MIME size: {formatMimeBytes(mimeEstimate.estimatedMimeBytes)} /{' '}
              {formatMimeBytes(maxRawMessageBytes)}
            </span>
            {mimeUsageRatio > 1 && <span>Exceeds Gmail 25 MB limit</span>}
            {mimeUsageRatio <= 1 && mimeUsageRatio > 0.85 && (
              <span>Approaching Gmail 25 MB limit</span>
            )}
          </div>
        )}
      </div>

      {/* Bottom Action Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2.5 border-t border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-4 py-3">
        <div className="flex flex-wrap items-center gap-2">
          <GmailSendButton
            onClick={() => handleInitiateSend()}
            loading={previewLoading || isSending}
            disabled={isSending || authorizing}
            label={isSending ? 'Sending...' : 'Send'}
          />

          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={isSending || authorizing}
            onClick={() => setScheduleModalOpen(true)}
            leftIcon={<CalendarClock className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Schedule Send
          </Button>

          <Button
            type="button"
            size="sm"
            variant="outline"
            loading={manualSaving || saveStatus === 'saving'}
            disabled={isSending}
            onClick={handleManualSave}
            leftIcon={<Save className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Save Draft
          </Button>

          <Button
            type="button"
            size="sm"
            variant="secondary"
            onClick={() => setAiGeneratorOpen(true)}
            leftIcon={<Sparkles className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            AI Generate
          </Button>

          <Button
            type="button"
            size="sm"
            variant="secondary"
            onClick={() => handleOpenAIWriting('rewrite')}
            leftIcon={<Wand2 className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            AI Improve
          </Button>

          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() => setSmartReplyOpen(true)}
            leftIcon={<Reply className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Smart Reply
          </Button>

          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() => setSummarizerOpen(true)}
            leftIcon={<ListChecks className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Summarize
          </Button>

          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() => setTranslatorOpen(true)}
            leftIcon={<Languages className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Translate
          </Button>

          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() => setTemplatePickerOpen(true)}
            leftIcon={<LayoutTemplate className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Use Template
          </Button>

          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() => setSaveTemplateOpen(true)}
            leftIcon={<BookmarkPlus className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Save as Template
          </Button>

          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() => setVersionsOpen(true)}
            leftIcon={<History className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Versions
          </Button>

          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() => setPreviewOpen(true)}
            leftIcon={<Eye className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Preview
          </Button>
        </div>

        <div className="flex items-center gap-2">
          <span className="hidden text-[11px] text-[var(--color-text-muted)] md:inline">
            {readiness?.can_send
              ? 'Connected to Gmail · Ready to send'
              : 'Saved locally · Explicit confirmation required to send'}
          </span>

          <Button
            type="button"
            size="sm"
            variant="ghost"
            onClick={() => setDiscardDialogOpen(true)}
            className="text-[var(--color-error-text)] hover:bg-[var(--color-error-soft)]"
            leftIcon={<Trash2 className="h-3.5 w-3.5" strokeWidth={1.75} />}
          >
            Discard
          </Button>
        </div>
      </div>

      {/* Phase 10 AI Email Generator Modal */}
      <Modal
        open={aiGeneratorOpen}
        onClose={() => setAiGeneratorOpen(false)}
        title="AI Email Generator"
        description="Generate personalized email body drafts with Gemini. Review and choose whether to replace or insert at cursor."
        size="lg"
        className="max-w-[860px]"
      >
        <EmailGeneratorPanel
          mode="compose"
          draftId={draftId}
          hasExistingBody={Boolean(bodyText.trim())}
          onInsertAtCursor={handleInsertGeneratedAtCursor}
          onReplaceContent={handleReplaceWithGenerated}
          onClose={() => setAiGeneratorOpen(false)}
        />
      </Modal>

      {/* Phase 11 AI Email Writing Improvement Modal */}
      <Modal
        open={aiWritingOpen}
        onClose={() => setAiWritingOpen(false)}
        title="AI Writing Improvement Toolkit"
        description="Rewrite, check grammar, adjust tone, shorten, expand, or polish your email with Gemini. Review the side-by-side comparison before applying."
        size="lg"
        className="max-w-[920px]"
      >
        <AIWritingWorkspace
          initialTool={aiWritingInitialTool}
          mode="compose"
          initialText={aiWritingInitialText}
          fullBodyText={bodyText}
          selectionScope={aiWritingScope}
          onSwitchToFullBody={handleSwitchWritingToFullBody}
          draftId={draftId}
          editorRevision={bodyRevision}
          onReplaceContent={handleReplaceWithImproved}
          onInsertContent={handleInsertImproved}
          onClose={() => setAiWritingOpen(false)}
        />
      </Modal>

      {/* Phase 12 Smart Reply Modal */}
      <Modal
        open={smartReplyOpen}
        onClose={() => setSmartReplyOpen(false)}
        title="Smart Reply Generator"
        description="Paste the incoming email and generate 1–3 context-aware replies without inventing commitments."
        size="lg"
        className="max-w-[900px]"
      >
        <SmartReplyPanel
          mode="compose"
          draftId={draftId}
          hasExistingBody={Boolean(bodyText.trim())}
          editorRevision={bodyRevision}
          onInsertReply={handleInsertSmartReply}
          onReplaceReply={handleReplaceWithSmartReply}
        />
      </Modal>

      {/* Phase 12 Email Summarizer Modal */}
      <Modal
        open={summarizerOpen}
        onClose={() => setSummarizerOpen(false)}
        title="Email Summarizer"
        description="Summarize email content into structured takeaways, dates, decisions, and action items."
        size="lg"
        className="max-w-[900px]"
      >
        <EmailSummarizer
          mode="compose"
          initialEmailContent={bodyText}
          draftId={draftId}
          onOpenInCompose={handleInsertSummary}
        />
      </Modal>

      {/* Phase 12 Email Translator Modal */}
      <Modal
        open={translatorOpen}
        onClose={() => setTranslatorOpen(false)}
        title="Email Translator"
        description="Translate your email across 20 languages with side-by-side comparison and confirmation before replacing."
        size="lg"
        className="max-w-[920px]"
      >
        <EmailTranslator
          mode="compose"
          initialEmailContent={bodyText}
          draftId={draftId}
          hasExistingBody={Boolean(bodyText.trim())}
          editorRevision={bodyRevision}
          onInsertTranslation={handleInsertTranslation}
          onReplaceTranslation={handleReplaceWithTranslation}
        />
      </Modal>

      {/* Phase 12 AI Subject Generator Modal */}
      <Modal
        open={subjectGenOpen}
        onClose={() => setSubjectGenOpen(false)}
        title="AI Subject Generator"
        description="Generate 3–5 relevant subject lines based on your email body. Existing body text is never modified."
        size="lg"
        className="max-w-[860px]"
      >
        <SubjectGenerator
          mode="compose"
          initialEmailBody={bodyText}
          existingSubject={subject}
          draftId={draftId}
          composeRevision={bodyRevision + subjectRevision}
          onApplySubject={handleApplyGeneratedSubject}
        />
      </Modal>

      {/* Live Preview Modal */}
      <Modal
        open={previewOpen}
        onClose={() => setPreviewOpen(false)}
        title="Email Preview"
        description="Sanitized preview of how your formatted local draft renders."
        size="lg"
        footer={
          <Button type="button" size="sm" variant="outline" onClick={() => setPreviewOpen(false)}>
            Close preview
          </Button>
        }
      >
        <EmailPreview draft={previewDraft} showActions={false} className="border-0" />
      </Modal>

      {/* Phase 13 Use Template Picker + Variable Preview Modal */}
      <ComposeTemplatePickerModal
        open={templatePickerOpen}
        onClose={() => setTemplatePickerOpen(false)}
        onInsertAtCursor={handleInsertTemplateAtCursor}
        onReplaceDraft={handleRequestReplaceWithTemplate}
      />

      {/* Phase 13 Save Current Email as Template Modal */}
      <SaveAsTemplateModal
        open={saveTemplateOpen}
        onClose={() => setSaveTemplateOpen(false)}
        subject={subject}
        bodyHtml={bodyHtml}
        onSaved={(created) => {
          showToast({
            title: 'Saved to Template Library',
            description: `"${created?.name || 'Template'}" is ready for reuse.`,
            variant: 'success',
            duration: 2600,
          });
        }}
      />

      {/* Phase 13 Draft Version History & Visual Diff Modal */}
      <ComposeVersionHistoryModal
        open={versionsOpen}
        onClose={() => setVersionsOpen(false)}
        draftId={draftId}
        onVersionRestored={handleVersionRestoredInCompose}
      />

      {/* Phase 13 Template Replacement Confirmation Dialog */}
      <Dialog
        open={Boolean(pendingTemplateReplace)}
        onClose={() => setPendingTemplateReplace(null)}
        onConfirm={async () => {
          const payload = pendingTemplateReplace;
          setPendingTemplateReplace(null);
          if (payload) await applyTemplateReplacement(payload);
        }}
        title="Replace current email with template?"
        description="This will replace your current subject and message body with the selected template. If this draft is saved, a version checkpoint will be created automatically first. Recipients and attachments will stay unchanged."
        confirmLabel="Replace content"
        cancelLabel="Keep current email"
        intent="primary"
      />

      {/* Discard Confirmation Dialog */}
      <Dialog
        open={discardDialogOpen}
        onClose={() => setDiscardDialogOpen(false)}
        onConfirm={handleConfirmDiscard}
        title="Discard email draft?"
        description="This permanently deletes the draft and any uploaded attachments from your local workspace."
        confirmLabel="Discard draft"
        cancelLabel="Keep editing"
        intent="destructive"
        loading={discarding}
      />

      {/* Phase 16 Incremental Gmail Send Authorization Modal */}
      <SendAuthorizationDialog
        open={authDialogOpen}
        onClose={() => setAuthDialogOpen(false)}
        reasonCode={authDialogReason}
        connectedEmail={readiness?.google_email || null}
        authorizing={authorizing}
        onAuthorize={handleAuthorizeGmailSend}
      />

      {/* Phase 16 Mandatory Email Send Preview & Explicit Confirmation Modal */}
      <SendConfirmationDialog
        open={confirmOpen}
        onClose={closeConfirmDialog}
        onConfirm={confirmSend}
        previewData={previewData}
        isSending={isSending}
      />

      {/* Phase 16 Honest Send Outcome / Uncertain Reconciliation / Safe Retry Modal */}
      <SendResultDialog
        open={resultDialogOpen}
        onClose={closeResultDialog}
        attempt={lastAttempt}
        message={resultMessage}
        reconciling={reconciling}
        reconciliationMessage={reconciliationMessage}
        onReconcile={reconcileLastAttempt}
        onRetryFailed={(failedAttempt) =>
          handleInitiateSend({ retriedFromAttemptId: failedAttempt?.id || null })
        }
        onViewSentHistory={onViewSentHistory}
        onComposeNew={onComposeNew}
      />

      {/* Phase 18 Schedule Send Confirmation Banner & Modal */}
      {lastScheduledNotice && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--color-success-border)] bg-[var(--color-success-soft)] px-4 py-2 text-xs text-[var(--color-success-text)]"
        >
          <span>
            Scheduled for <strong>{lastScheduledNotice.local_label}</strong> via Gmail.
          </span>
          <div className="flex items-center gap-3">
            <Link to="/app/email/scheduled" className="font-semibold underline">
              View Scheduled Emails
            </Link>
            <button
              type="button"
              onClick={() => setLastScheduledNotice(null)}
              className="underline"
            >
              Dismiss
            </button>
          </div>
        </div>
      )}

      <ScheduleSendModal
        open={scheduleModalOpen}
        onClose={() => setScheduleModalOpen(false)}
        draftId={draftId}
        senderConnectionId={readiness?.connection_id || null}
        senderEmail={effectiveFromEmail}
        toEmails={(toRecipients || [])
          .map((r) => (typeof r === 'string' ? r : r?.email))
          .filter(Boolean)}
        ccEmails={(ccRecipients || [])
          .map((r) => (typeof r === 'string' ? r : r?.email))
          .filter(Boolean)}
        bccEmails={(bccRecipients || [])
          .map((r) => (typeof r === 'string' ? r : r?.email))
          .filter(Boolean)}
        subject={subject}
        bodyHtml={bodyHtml}
        bodyText={bodyText}
        attachmentIds={(attachments || [])
          .map((a) => a?.outgoing_attachment_id)
          .filter(Boolean)}
        attachmentCount={(attachments || []).length}
        onScheduled={(scheduled) => {
          setLastScheduledNotice(scheduled);
          showToast({
            variant: 'success',
            title: 'Email scheduled',
            description: `Queued for ${scheduled?.local_label || 'future sending'}.`,
          });
        }}
      />
    </section>
  );
}
