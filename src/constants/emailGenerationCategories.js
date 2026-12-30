/**
 * Phase 10 predefined AI email generation category groups (5 groups, 28 categories + General)
 * and communication style options.
 *
 * Categories guide Gemini generation prompts without becoming hardcoded templates.
 */

export const EMAIL_CATEGORY_GROUPS = [
  { id: 'general', label: 'General' },
  { id: 'professional', label: 'Professional' },
  { id: 'academic', label: 'Academic' },
  { id: 'career', label: 'Career' },
  { id: 'personal', label: 'Personal' },
  { id: 'customer_communication', label: 'Customer Communication' },
];

export const EMAIL_GENERATION_CATEGORIES = [
  {
    id: 'general',
    group: 'general',
    label: 'General Email',
    description: 'Write any email from a natural-language goal or brief.',
    examplePurpose: 'Follow up with Sam about our upcoming Thursday launch checklist.',
  },
  // Professional (6)
  {
    id: 'business_inquiry',
    group: 'professional',
    label: 'Business Inquiry',
    description: 'Ask about products, services, pricing, or commercial terms.',
    examplePurpose: 'Inquire about enterprise licensing options for a 40-person team.',
  },
  {
    id: 'meeting_request',
    group: 'professional',
    label: 'Meeting Request',
    description: 'Propose a meeting with clear agenda and scheduling options.',
    examplePurpose: 'Request a 30-minute kickoff call next week to align on Q3 deliverables.',
  },
  {
    id: 'client_communication',
    group: 'professional',
    label: 'Client Communication',
    description: 'Share proactive updates, decisions, or next steps with a client.',
    examplePurpose: 'Confirm delivery of Phase 2 designs and request feedback by Friday.',
  },
  {
    id: 'project_update',
    group: 'professional',
    label: 'Project Update',
    description: 'Summarize progress, blockers, and next milestones concisely.',
    examplePurpose: 'Share weekly status update on the migration project and next sprint goals.',
  },
  {
    id: 'business_proposal',
    group: 'professional',
    label: 'Business Proposal',
    description: 'Present a tailored proposal and recommended next step.',
    examplePurpose: 'Propose a 6-week UX audit engagement tailored to their checkout flow.',
  },
  {
    id: 'partnership_request',
    group: 'professional',
    label: 'Partnership Request',
    description: 'Initiate a strategic or co-marketing partnership conversation.',
    examplePurpose: 'Explore a co-hosted webinar series between our product teams.',
  },
  // Academic (6)
  {
    id: 'professor_communication',
    group: 'academic',
    label: 'Professor Communication',
    description: 'Communicate respectfully with faculty about courses or research.',
    examplePurpose: 'Request office hours to discuss my capstone project topic.',
  },
  {
    id: 'assignment_clarification',
    group: 'academic',
    label: 'Assignment Clarification',
    description: 'Ask targeted questions about grading rubrics or assignment scope.',
    examplePurpose: 'Clarify whether Problem 3 in Assignment 4 requires empirical benchmarks.',
  },
  {
    id: 'leave_request',
    group: 'academic',
    label: 'Leave Request',
    description: 'Request excused absence with dates and catch-up plan.',
    examplePurpose: 'Request excused absence from Wednesday lecture due to a medical appointment.',
  },
  {
    id: 'internship_request',
    group: 'academic',
    label: 'Internship Request',
    description: 'Inquire about academic, lab, or summer research internships.',
    examplePurpose: 'Express interest in joining your lab as a summer undergraduate researcher.',
  },
  {
    id: 'recommendation_request',
    group: 'academic',
    label: 'Recommendation Request',
    description: 'Politely ask a professor or mentor for a recommendation letter.',
    examplePurpose: 'Ask if you would be willing to write a recommendation letter for graduate school.',
  },
  {
    id: 'college_admin_communication',
    group: 'academic',
    label: 'College Administration Communication',
    description: 'Contact registrar, admissions, or financial aid offices clearly.',
    examplePurpose: 'Request verification of my enrollment status for an external scholarship.',
  },
  // Career (6)
  {
    id: 'job_application',
    group: 'career',
    label: 'Job Application',
    description: 'Introduce your candidacy concisely for an open role.',
    examplePurpose: 'Apply for the Full-Stack Software Engineer position highlighting relevant experience.',
  },
  {
    id: 'internship_application',
    group: 'career',
    label: 'Internship Application',
    description: 'Apply for an industry internship with clear availability.',
    examplePurpose: 'Apply for the Summer Product Design Internship starting in June.',
  },
  {
    id: 'recruiter_outreach',
    group: 'career',
    label: 'Recruiter Outreach',
    description: 'Reach out directly to a recruiter about relevant roles.',
    examplePurpose: 'Connect regarding backend engineering openings on the platform team.',
  },
  {
    id: 'interview_follow_up',
    group: 'career',
    label: 'Interview Follow-Up',
    description: 'Thank interviewers and reinforce genuine interest after an interview.',
    examplePurpose: 'Thank the hiring panel for today’s technical interview and reiterate enthusiasm.',
  },
  {
    id: 'referral_request',
    group: 'career',
    label: 'Referral Request',
    description: 'Politely ask a contact for an internal job referral.',
    examplePurpose: 'Ask if you would feel comfortable referring me for the Data Analyst role.',
  },
  {
    id: 'resume_submission',
    group: 'career',
    label: 'Resume Submission Email',
    description: 'Write a crisp cover note accompanying your resume.',
    examplePurpose: 'Submit my updated resume for the Frontend Developer opening.',
  },
  // Personal (5)
  {
    id: 'invitation',
    group: 'personal',
    label: 'Invitation',
    description: 'Invite friends, family, or colleagues to an event or gathering.',
    examplePurpose: 'Invite close friends to a dinner celebration on Saturday evening.',
  },
  {
    id: 'thank_you',
    group: 'personal',
    label: 'Thank-You Email',
    description: 'Express sincere gratitude after help, hospitality, or mentorship.',
    examplePurpose: 'Thank Jamie for reviewing my portfolio and sharing helpful feedback.',
  },
  {
    id: 'apology',
    group: 'personal',
    label: 'Apology',
    description: 'Offer a genuine, accountable apology and clear follow-through.',
    examplePurpose: 'Apologize for missing yesterday’s coffee catch-up and propose rescheduling.',
  },
  {
    id: 'general_request',
    group: 'personal',
    label: 'General Request',
    description: 'Make a courteous, straightforward personal ask.',
    examplePurpose: 'Ask if we can swap volunteer shifts for next Sunday morning.',
  },
  {
    id: 'personal_update',
    group: 'personal',
    label: 'Personal Update',
    description: 'Share life news or reconnect warmly with someone you know.',
    examplePurpose: 'Share a quick update about my move to Seattle and catch up soon.',
  },
  // Customer Communication (5)
  {
    id: 'customer_inquiry',
    group: 'customer_communication',
    label: 'Customer Inquiry',
    description: 'Ask a company about an order, plan, billing, or policy.',
    examplePurpose: 'Ask about shipping status and warranty coverage for my recent order.',
  },
  {
    id: 'service_request',
    group: 'customer_communication',
    label: 'Service Request',
    description: 'Request a maintenance visit, account update, or service change.',
    examplePurpose: 'Request an update to our billing address and annual invoice schedule.',
  },
  {
    id: 'complaint_response',
    group: 'customer_communication',
    label: 'Complaint Response',
    description: 'Respond empathetically to a customer concern with clear resolution.',
    examplePurpose: 'Acknowledge the delayed shipment, apologize sincerely, and share tracking details.',
  },
  {
    id: 'support_communication',
    group: 'customer_communication',
    label: 'Support Communication',
    description: 'Deliver clear, helpful troubleshooting or support guidance.',
    examplePurpose: 'Guide the customer through resetting two-factor authentication step by step.',
  },
  {
    id: 'feedback_request',
    group: 'customer_communication',
    label: 'Feedback Request',
    description: 'Politely invite product, service, or experience feedback.',
    examplePurpose: 'Invite customers to share brief feedback after completing onboarding.',
  },
];

export const COMMUNICATION_STYLES = [
  {
    id: 'professional',
    label: 'Professional',
    description: 'Clear, balanced, and workplace-ready.',
  },
  {
    id: 'formal',
    label: 'Formal',
    description: 'Structured, respectful, and traditional.',
  },
  {
    id: 'informal',
    label: 'Informal',
    description: 'Warm, approachable, and conversational.',
  },
];

export const PERSONALIZATION_FIELD_META = {
  sender_name: 'Sender Name',
  sender_role: 'Sender Role',
  sender_organization: 'Sender Organization',
  recipient_name: 'Recipient Name',
  recipient_role: 'Recipient Role',
  recipient_organization: 'Recipient Organization',
  relationship: 'Relationship',
};

export function getCategoryById(categoryId) {
  return (
    EMAIL_GENERATION_CATEGORIES.find((item) => item.id === categoryId) ||
    EMAIL_GENERATION_CATEGORIES[0]
  );
}

/**
 * Build the exact minimal payload that will be sent to the backend and Gemini.
 * Omits empty optional fields so users can inspect and control every byte sent.
 */
export function buildGenerationRequestPayload(formState, { draftId = null } = {}) {
  const payload = {
    category: formState.category || 'general',
    communication_style: formState.communicationStyle || 'professional',
    variation_count: Number(formState.variationCount) || 1,
  };

  const trimmedPurpose = (formState.purpose || '').trim();
  if (trimmedPurpose) payload.purpose = trimmedPurpose;

  const trimmedContext = (formState.backgroundContext || '').trim();
  if (trimmedContext) payload.background_context = trimmedContext;

  const cleanedKeyPoints = (formState.keyPoints || [])
    .map((point) => String(point || '').trim())
    .filter(Boolean);
  if (cleanedKeyPoints.length > 0) payload.key_points = cleanedKeyPoints;

  const trimmedInstructions = (formState.additionalInstructions || '').trim();
  if (trimmedInstructions) payload.additional_instructions = trimmedInstructions;

  const personalizationMap = {
    sender_name: formState.senderName,
    sender_role: formState.senderRole,
    sender_organization: formState.senderOrganization,
    recipient_name: formState.recipientName,
    recipient_role: formState.recipientRole,
    recipient_organization: formState.recipientOrganization,
    relationship: formState.relationship,
  };

  Object.entries(personalizationMap).forEach(([key, value]) => {
    const cleaned = String(value || '').trim();
    if (cleaned) {
      payload[key] = cleaned;
    }
  });

  if (draftId) {
    payload.draft_id = draftId;
  }

  return payload;
}
