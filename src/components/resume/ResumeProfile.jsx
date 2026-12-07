import { useEffect, useState } from 'react';
import { AlertTriangle, Check, Edit3, Sparkles, X } from 'lucide-react';
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Textarea } from '@/components/ui';

export default function ResumeProfile({
  resume,
  onParse,
  onSaveCorrections,
  busyAction = '',
}) {
  const hasCorrections = Boolean(
    resume?.user_corrected_data && Object.keys(resume.user_corrected_data).length > 0,
  );
  const extracted = resume?.structured_data || {};
  const activeProfile = hasCorrections ? resume.user_corrected_data : extracted;
  const hasProfile = Boolean(activeProfile && Object.keys(activeProfile).length > 0);
  const isReady = resume?.processing_status === 'completed';

  const [editing, setEditing] = useState(false);
  const [draftName, setDraftName] = useState('');
  const [draftHeadline, setDraftHeadline] = useState('');
  const [draftLocation, setDraftLocation] = useState('');
  const [draftEmail, setDraftEmail] = useState('');
  const [draftPhone, setDraftPhone] = useState('');
  const [draftSummary, setDraftSummary] = useState('');
  const [draftTechnicalSkills, setDraftTechnicalSkills] = useState('');

  useEffect(() => {
    setDraftName(activeProfile?.personal_info?.full_name || '');
    setDraftHeadline(activeProfile?.personal_info?.headline || '');
    setDraftLocation(activeProfile?.personal_info?.location || '');
    setDraftEmail(activeProfile?.contact_info?.email || '');
    setDraftPhone(activeProfile?.contact_info?.phone || '');
    setDraftSummary(activeProfile?.summary || '');
    setDraftTechnicalSkills((activeProfile?.skills?.technical || []).join(', '));
  }, [resume?.id, hasCorrections, activeProfile]);

  const handleSave = async () => {
    const updated = {
      ...activeProfile,
      personal_info: {
        ...(activeProfile.personal_info || {}),
        full_name: draftName.trim() || null,
        headline: draftHeadline.trim() || null,
        location: draftLocation.trim() || null,
      },
      contact_info: {
        ...(activeProfile.contact_info || {}),
        email: draftEmail.trim() || null,
        phone: draftPhone.trim() || null,
      },
      summary: draftSummary.trim() || null,
      skills: {
        ...(activeProfile.skills || {}),
        technical: draftTechnicalSkills
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
      },
    };
    await onSaveCorrections(updated);
    setEditing(false);
  };

  if (!hasProfile) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Structured Resume Profile</CardTitle>
          <CardDescription>
            Extract factual contact info, education, experience, skills, projects, and certifications
            without inventing missing data.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button
            type="button"
            variant="primary"
            size="sm"
            loading={busyAction === 'parse'}
            disabled={!isReady}
            leftIcon={<Sparkles className="h-3.5 w-3.5" strokeWidth={1.75} />}
            onClick={() => onParse(false)}
          >
            Extract Structured Profile with AI
          </Button>
          {!isReady && (
            <p className="mt-2 text-xs text-[var(--color-text-muted)]">
              Text extraction must complete before structured parsing can run.
            </p>
          )}
        </CardContent>
      </Card>
    );
  }

  const uncertain = resume?.uncertain_fields || activeProfile?.uncertain_fields || [];
  const skills = activeProfile?.skills || {};

  return (
    <Card>
      <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <CardTitle>Structured Resume Profile</CardTitle>
            <Badge variant={hasCorrections ? 'brand' : 'neutral'}>
              {hasCorrections ? 'User Corrected' : 'Extracted Facts'}
            </Badge>
          </div>
          <CardDescription>
            Factual fields parsed directly from your resume. Editing saves user corrections without
            overwriting the original extracted facts.
          </CardDescription>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {!editing ? (
            <>
              <Button
                type="button"
                variant="outline"
                size="sm"
                leftIcon={<Edit3 className="h-3.5 w-3.5" strokeWidth={1.75} />}
                onClick={() => setEditing(true)}
              >
                Edit Corrections
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                loading={busyAction === 'parse'}
                onClick={() => onParse(true)}
              >
                Re-parse
              </Button>
            </>
          ) : (
            <>
              <Button
                type="button"
                variant="primary"
                size="sm"
                loading={busyAction === 'update'}
                leftIcon={<Check className="h-3.5 w-3.5" strokeWidth={1.75} />}
                onClick={handleSave}
              >
                Save Corrections
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                leftIcon={<X className="h-3.5 w-3.5" strokeWidth={1.75} />}
                onClick={() => setEditing(false)}
              >
                Cancel
              </Button>
            </>
          )}
        </div>
      </CardHeader>
      <CardContent className="space-y-5">
        {uncertain.length > 0 && (
          <div className="rounded-[var(--radius-md)] border border-[var(--color-warning-border)] bg-[var(--color-warning-soft)] p-3 text-xs text-[var(--color-warning-text)]">
            <p className="flex items-center gap-1.5 font-semibold">
              <AlertTriangle className="h-3.5 w-3.5" strokeWidth={1.75} />
              Uncertain or Partial Fields ({uncertain.length})
            </p>
            <ul className="mt-1 list-disc space-y-0.5 pl-5">
              {uncertain.map((item, idx) => (
                <li key={`${item.field}-${idx}`}>
                  <span className="font-medium">{item.field}:</span> {item.reason}
                </li>
              ))}
            </ul>
          </div>
        )}

        {editing ? (
          <div className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">Full Name</label>
                <Input value={draftName} onChange={(e) => setDraftName(e.target.value)} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">Headline</label>
                <Input value={draftHeadline} onChange={(e) => setDraftHeadline(e.target.value)} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">Location</label>
                <Input value={draftLocation} onChange={(e) => setDraftLocation(e.target.value)} />
              </div>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">Email</label>
                <Input value={draftEmail} onChange={(e) => setDraftEmail(e.target.value)} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">Phone</label>
                <Input value={draftPhone} onChange={(e) => setDraftPhone(e.target.value)} />
              </div>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">Summary</label>
              <Textarea rows={3} value={draftSummary} onChange={(e) => setDraftSummary(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]">
                Technical Skills (comma-separated)
              </label>
              <Input
                value={draftTechnicalSkills}
                onChange={(e) => setDraftTechnicalSkills(e.target.value)}
              />
            </div>
          </div>
        ) : (
          <div className="space-y-4 text-sm">
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <p className="text-xs font-medium uppercase tracking-wide text-[var(--color-text-muted)]">
                  Personal Information
                </p>
                <p className="mt-1 font-semibold text-[var(--color-text)]">
                  {activeProfile?.personal_info?.full_name || 'Not found'}
                </p>
                {activeProfile?.personal_info?.headline && (
                  <p className="text-xs text-[var(--color-text-secondary)]">
                    {activeProfile.personal_info.headline}
                  </p>
                )}
                {activeProfile?.personal_info?.location && (
                  <p className="text-xs text-[var(--color-text-muted)]">
                    {activeProfile.personal_info.location}
                  </p>
                )}
              </div>
              <div>
                <p className="text-xs font-medium uppercase tracking-wide text-[var(--color-text-muted)]">
                  Contact Information
                </p>
                <p className="mt-1 text-xs text-[var(--color-text)]">
                  Email: {activeProfile?.contact_info?.email || 'Not found'}
                </p>
                <p className="text-xs text-[var(--color-text)]">
                  Phone: {activeProfile?.contact_info?.phone || 'Not found'}
                </p>
                {activeProfile?.contact_info?.linkedin && (
                  <p className="truncate text-xs text-[var(--color-text-secondary)]">
                    LinkedIn: {activeProfile.contact_info.linkedin}
                  </p>
                )}
                {activeProfile?.contact_info?.github && (
                  <p className="truncate text-xs text-[var(--color-text-secondary)]">
                    GitHub: {activeProfile.contact_info.github}
                  </p>
                )}
              </div>
            </div>

            {activeProfile?.summary && (
              <div>
                <p className="text-xs font-medium uppercase tracking-wide text-[var(--color-text-muted)]">
                  Summary
                </p>
                <p className="mt-1 text-sm text-[var(--color-text-secondary)]">{activeProfile.summary}</p>
              </div>
            )}

            <div>
              <p className="text-xs font-medium uppercase tracking-wide text-[var(--color-text-muted)]">
                Skills
              </p>
              <div className="mt-1.5 space-y-1 text-xs text-[var(--color-text-secondary)]">
                {['technical', 'tools', 'languages', 'soft', 'other'].map((group) => {
                  const list = skills[group] || [];
                  if (!list.length) return null;
                  return (
                    <p key={group}>
                      <span className="font-medium capitalize text-[var(--color-text)]">{group}: </span>
                      {list.join(', ')}
                    </p>
                  );
                })}
              </div>
            </div>

            {(activeProfile?.experience || []).length > 0 && (
              <div>
                <p className="text-xs font-medium uppercase tracking-wide text-[var(--color-text-muted)]">
                  Work Experience
                </p>
                <div className="mt-2 space-y-3">
                  {activeProfile.experience.map((exp, idx) => (
                    <div
                      key={`${exp.company}-${idx}`}
                      className="border-l-2 border-[var(--color-border-strong)] pl-3"
                    >
                      <p className="font-medium text-[var(--color-text)]">
                        {exp.role || 'Role not specified'} · {exp.company || 'Company not specified'}
                      </p>
                      <p className="text-xs text-[var(--color-text-muted)]">
                        {[exp.start_date, exp.is_current ? 'Present' : exp.end_date]
                          .filter(Boolean)
                          .join(' – ') || 'Dates not specified'}
                      </p>
                      {(exp.bullets || []).length > 0 && (
                        <ul className="mt-1 list-disc space-y-0.5 pl-4 text-xs text-[var(--color-text-secondary)]">
                          {exp.bullets.map((b, bIdx) => (
                            <li key={bIdx}>{b}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {(activeProfile?.education || []).length > 0 && (
              <div>
                <p className="text-xs font-medium uppercase tracking-wide text-[var(--color-text-muted)]">
                  Education
                </p>
                <div className="mt-1.5 space-y-2 text-xs">
                  {activeProfile.education.map((edu, idx) => (
                    <div key={`${edu.institution}-${idx}`}>
                      <p className="font-medium text-[var(--color-text)]">
                        {edu.degree} {edu.field_of_study ? `in ${edu.field_of_study}` : ''} — {edu.institution}
                      </p>
                      <p className="text-[var(--color-text-muted)]">
                        {[edu.start_date, edu.end_date, edu.grade].filter(Boolean).join(' · ')}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {(activeProfile?.projects || []).length > 0 && (
              <div>
                <p className="text-xs font-medium uppercase tracking-wide text-[var(--color-text-muted)]">
                  Projects
                </p>
                <div className="mt-1.5 space-y-2 text-xs">
                  {activeProfile.projects.map((proj, idx) => (
                    <div key={`${proj.name}-${idx}`}>
                      <p className="font-medium text-[var(--color-text)]">{proj.name}</p>
                      {proj.description && (
                        <p className="text-[var(--color-text-secondary)]">{proj.description}</p>
                      )}
                      {(proj.technologies || []).length > 0 && (
                        <p className="text-[var(--color-text-muted)]">
                          Tech: {proj.technologies.join(', ')}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {(activeProfile?.certifications || []).length > 0 && (
              <div>
                <p className="text-xs font-medium uppercase tracking-wide text-[var(--color-text-muted)]">
                  Certifications
                </p>
                <ul className="mt-1 list-disc space-y-0.5 pl-4 text-xs text-[var(--color-text-secondary)]">
                  {activeProfile.certifications.map((cert, idx) => (
                    <li key={idx}>
                      {cert.name}
                      {cert.issuer ? ` — ${cert.issuer}` : ''}
                      {cert.date ? ` (${cert.date})` : ''}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
