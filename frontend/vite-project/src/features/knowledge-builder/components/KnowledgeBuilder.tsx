import React, { useState, useCallback, useRef, useEffect } from 'react';
import { BookOpen, RefreshCw, LayoutGrid, AlertCircle, Loader2 } from 'lucide-react';
import { Stepper } from './Stepper';
import { HowItWorks } from './HowItWorks';
import { TopicInput } from './TopicInput';
import { SelectableList } from './SelectableList';
import { BuildingStep } from './BuildingStep';
import { useAppContext } from '../../../app/AppContext';
import { pipelineApi } from '../../../services/api';
import type { SubTopic, Domain, SourceLink } from '../data/kbMockData';
import './KnowledgeBuilder.css';

type KBStep = 1 | 2 | 3 | 4 | 5;

export const KnowledgeBuilder: React.FC = () => {
  const { selectedProjectId, incrementKB, loadingProject } = useAppContext();

  const [step, setStep] = useState<KBStep>(1);
  const [topic, setTopic] = useState('');
  const [subTopics, setSubTopics] = useState<SubTopic[]>([]);
  const [domains, setDomains] = useState<Domain[]>([]);
  const [links, setLinks] = useState<SourceLink[]>([]);

  const [sessionId, setSessionId] = useState<string | null>(null);
  const [polling, setPolling] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const pollingRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Cleanup polling on unmount
  useEffect(() => {
    return () => {
      if (pollingRef.current) clearTimeout(pollingRef.current);
    };
  }, []);

  // ── Poll for status until interrupt or completion ──────────
  const pollStatus = useCallback(
    async (sid: string, onInterrupt: (data: unknown) => void) => {
      setPolling(true);
      setError(null);

      const poll = async () => {
        try {
          const res = await pipelineApi.getStatus(sid);

          if (res.pipeline_status === 'awaiting_input' && res.interrupt) {
            setPolling(false);
            onInterrupt(res.interrupt);
          } else if (res.pipeline_status === 'done') {
            setPolling(false);
            // Pipeline finished early (e.g. no sources)
            setStep(5);
          } else if (res.pipeline_status === 'failed') {
            setPolling(false);
            setError(res.error || 'Pipeline failed');
          } else {
            // Still processing — poll again
            pollingRef.current = setTimeout(poll, 1500);
          }
        } catch (err) {
          setPolling(false);
          setError(err instanceof Error ? err.message : 'Polling failed');
        }
      };
      poll();
    },
    []
  );

  // ── Step 1 → 2: start pipeline & wait for sub-topic interrupt ──
  const handleFetchSubTopics = useCallback(async () => {
    if (!topic.trim() || !selectedProjectId) return;
    setError(null);

    try {
      // Start pipeline
      const res = await pipelineApi.start(topic.trim(), selectedProjectId);
      setSessionId(res.session_id);

      // Poll for sub-topic interrupt
      pollStatus(res.session_id, (interrupt: unknown) => {
        const data = interrupt as { type: string; sub_subjects_by_category?: Record<string, string[]> };
        if (data.type === 'sub_subject_selection' && data.sub_subjects_by_category) {
          const items: SubTopic[] = [];
          for (const [cat, names] of Object.entries(data.sub_subjects_by_category)) {
            for (const name of names) {
              items.push({
                id: `st-${cat}-${name}`,
                name,
                category: cat as SubTopic['category'],
                selected: false,
              });
            }
          }
          setSubTopics(items);
          setStep(2);
        }
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to start pipeline');
    }
  }, [topic, selectedProjectId, pollStatus]);

  // ── Step 2 → 3: resume with sub-topics, wait for domain interrupt ──
  const handleGetDomains = useCallback(async () => {
    if (!sessionId) return;
    setError(null);

    const selected = subTopics.filter((s) => s.selected).map((s) => s.name);
    try {
      await pipelineApi.resume(sessionId, selected);

      pollStatus(sessionId, (interrupt: unknown) => {
        const data = interrupt as { type: string; domains_by_subject?: Record<string, string[]> };
        if (data.type === 'domain_selection' && data.domains_by_subject) {
          const uniqueDomains = new Set<string>();
          for (const domList of Object.values(data.domains_by_subject)) {
            for (const d of domList) uniqueDomains.add(d);
          }
          const items: Domain[] = Array.from(uniqueDomains).map((d, i) => ({
            id: `d-${i}`,
            name: d,
            selected: false,
          }));
          setDomains(items);
          setStep(3);
        }
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to resume');
    }
  }, [sessionId, subTopics, pollStatus]);

  // ── Step 3 → 4: resume with domains, wait for source interrupt ──
  const handleGetLinks = useCallback(async () => {
    if (!sessionId) return;
    setError(null);

    const selected = domains.filter((d) => d.selected).map((d) => d.name);
    try {
      await pipelineApi.resume(sessionId, selected);

      pollStatus(sessionId, (interrupt: unknown) => {
        const data = interrupt as {
          type: string;
          sources?: Array<{ url: string; domain: string; type: string; status: string }>;
        };
        if (data.type === 'source_selection' && data.sources) {
          const items: SourceLink[] = data.sources.map((s, i) => ({
            id: `l-${i}`,
            url: s.url,
            type: (s.type === 'pdf' ? 'pdf' : 'web') as 'web' | 'pdf',
            selected: s.status !== 'exists', // pre-select new sources, deselect already-indexed
          }));
          setLinks(items);
          setStep(4);
        }
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to resume');
    }
  }, [sessionId, domains, pollStatus]);

  // ── Step 4 → 5: resume with links, go to building step ──
  const handleBuild = useCallback(async () => {
    if (!sessionId) return;
    setError(null);

    const selected = links.filter((l) => l.selected).map((l) => l.url);
    try {
      await pipelineApi.resume(sessionId, selected);
      setStep(5);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to start build');
    }
  }, [sessionId, links]);

  // Reset to step 1
  const handleBuildAnother = useCallback(() => {
    setTopic('');
    setSubTopics([]);
    setDomains([]);
    setLinks([]);
    setSessionId(null);
    setError(null);
    setStep(1);
  }, []);

  // Generic toggle, select-all, select-none, add
  const toggleItem = <T extends { id: string; selected: boolean }>(
    setter: React.Dispatch<React.SetStateAction<T[]>>
  ) => (id: string) => {
    setter((prev) => prev.map((i) => (i.id === id ? { ...i, selected: !i.selected } : i)));
  };

  const selectAll = <T extends { selected: boolean }>(
    setter: React.Dispatch<React.SetStateAction<T[]>>
  ) => () => setter((prev) => prev.map((i) => ({ ...i, selected: true })));

  const selectNone = <T extends { selected: boolean }>(
    setter: React.Dispatch<React.SetStateAction<T[]>>
  ) => () => setter((prev) => prev.map((i) => ({ ...i, selected: false })));

  // Add user suggestion (sub-topics)
  const addSubTopic = useCallback((name: string) => {
    const newItem: SubTopic = {
      id: `ust-${Date.now()}`,
      name,
      category: 'basic',
      selected: true,
      isUserSuggestion: true,
    };
    setSubTopics((prev) => [newItem, ...prev]);
  }, []);

  // Add user suggestion (domains)
  const addDomain = useCallback((name: string) => {
    const newItem: Domain = {
      id: `ud-${Date.now()}`,
      name,
      selected: true,
      isUserSuggestion: true,
    };
    setDomains((prev) => [newItem, ...prev]);
  }, []);

  // Add user suggestion (links)
  const addLink = useCallback((url: string) => {
    const isPdf = url.toLowerCase().endsWith('.pdf');
    const newItem: SourceLink = {
      id: `ul-${Date.now()}`,
      url,
      type: isPdf ? 'pdf' : 'web',
      selected: true,
      isUserSuggestion: true,
    };
    setLinks((prev) => [newItem, ...prev]);
  }, []);

  const selectedSubCount = subTopics.filter((s) => s.selected).length;
  const selectedDomainCount = domains.filter((d) => d.selected).length;
  const selectedLinkCount = links.filter((l) => l.selected).length;

  return (
    <aside className="knowledge-builder">
      {/* Header */}
      <div className="kb-header">
        <div className="kb-header-left">
          <div className="kb-header-icon">
            <BookOpen size={16} />
          </div>
          <h2 className="kb-header-title">Knowledge Builder</h2>
        </div>
        {step > 1 && step < 5 && (
          <button className="kb-reset-btn" onClick={handleBuildAnother} title="Reset">
            <RefreshCw size={14} />
          </button>
        )}
      </div>

      {/* Stepper */}
      <div className="kb-stepper">
        <Stepper activeStep={step >= 5 ? 5 : step} />
      </div>

      {/* Loading overlay for project refresh */}
      {loadingProject && (
        <div className="kb-loading-overlay">
          <Loader2 size={28} className="kb-loading-spinner" />
          <span>Loading knowledge base...</span>
        </div>
      )}

      {/* Error banner */}
      {error && (
        <div className="kb-error-banner">
          <AlertCircle size={14} />
          <span>{error}</span>
        </div>
      )}

      {/* Loading overlay for polling */}
      {polling && (
        <div className="kb-polling-overlay">
          <div className="kb-spinner-inline" />
          <span>Processing...</span>
        </div>
      )}

      {/* STEP 1: Topic */}
      {step === 1 && (
        <div className="kb-step-content">
          <p className="kb-description">
            Enter a topic to automatically discover sub-topics, relevant domains, and source documents to build your RAG knowledge base.
          </p>
          <HowItWorks />
          <TopicInput topic={topic} onTopicChange={setTopic} onFetch={handleFetchSubTopics} />
        </div>
      )}

      {/* STEP 2: Sub-topics */}
      {step === 2 && (
        <div className="kb-step-content">
          <div className="kb-step-badge">
            <LayoutGrid size={14} />
            Sub-topics for "{topic}"
          </div>
          <SelectableList
            items={subTopics.map((s) => ({ ...s, name: s.name }))}
            onToggle={toggleItem(setSubTopics)}
            onSelectAll={selectAll(setSubTopics)}
            onSelectNone={selectNone(setSubTopics)}
            onAdd={addSubTopic}
            suggestPlaceholder="Suggest a sub-topic..."
            groupByCategory
            categories={[
              { key: 'basic', label: 'Basic' },
              { key: 'medium', label: 'Medium' },
              { key: 'advanced', label: 'Advanced' },
            ]}
          />
          <button
            className="kb-next-btn"
            onClick={handleGetDomains}
            disabled={selectedSubCount === 0 || polling}
          >
            Next: Get Domains ({selectedSubCount}) &gt;
          </button>
        </div>
      )}

      {/* STEP 3: Domains */}
      {step === 3 && (
        <div className="kb-step-content">
          <div className="kb-step-badge">
            <LayoutGrid size={14} />
            Domains for selected sub-topics
          </div>
          <SelectableList
            items={domains}
            onToggle={toggleItem(setDomains)}
            onSelectAll={selectAll(setDomains)}
            onSelectNone={selectNone(setDomains)}
            onAdd={addDomain}
            suggestPlaceholder="Suggest a domain..."
            showIcon="globe"
          />
          <button
            className="kb-next-btn"
            onClick={handleGetLinks}
            disabled={selectedDomainCount === 0 || polling}
          >
            Next: Get Links ({selectedDomainCount}) &gt;
          </button>
        </div>
      )}

      {/* STEP 4: Links */}
      {step === 4 && (
        <div className="kb-step-content">
          <div className="kb-step-badge">
            <LayoutGrid size={14} />
            Sources for selected domains
          </div>
          <SelectableList
            items={links.map((l) => ({ ...l, name: l.url }))}
            onToggle={toggleItem(setLinks)}
            onSelectAll={selectAll(setLinks)}
            onSelectNone={selectNone(setLinks)}
            onAdd={addLink}
            suggestPlaceholder="Add a URL (use .pdf for PDFs)..."
            showIcon="globe"
            groupByType
          />
          <button
            className="kb-next-btn kb-build-btn"
            onClick={handleBuild}
            disabled={selectedLinkCount === 0 || polling}
          >
            Build Knowledge Base ({selectedLinkCount}) &gt;
          </button>
        </div>
      )}

      {/* STEP 5: Building → Complete */}
      {step === 5 && sessionId && (
        <BuildingStep
          sessionId={sessionId}
          summary={{
            topic,
            subTopicCount: selectedSubCount,
            domainCount: selectedDomainCount,
            sourceCount: selectedLinkCount,
          }}
          onBuildAnother={handleBuildAnother}
          onComplete={() => selectedProjectId && incrementKB(selectedProjectId)}
        />
      )}
    </aside>
  );
};
