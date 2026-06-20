import React, { useState, useRef, useEffect } from 'react';
import { Paperclip, Link, Send, ChevronDown, X, FileText, Link2 } from 'lucide-react';
import { AttachLinkModal } from './AttachLinkModal';
import { chatApi } from '../../../services/api';
import type { ChatAttachment } from '../../../services/api';

/* ── Model catalogue ────────────────────────────────────────── */
export interface ModelOption {
  id: string;
  label: string;
  provider: 'groq' | 'openai' | 'gemini' | 'claude' | 'sarvam';
}

export const MODEL_OPTIONS: ModelOption[] = [
  // Groq (fast inference)
  { id: 'groq/llama-3.3-70b-versatile',   label: 'Llama 3.3 70B',        provider: 'groq' },
  { id: 'groq/llama-3.1-8b-instant',      label: 'Llama 3.1 8B Instant', provider: 'groq' },
  { id: 'groq/gemma2-9b-it',              label: 'Gemma 2 9B',           provider: 'groq' },
  { id: 'groq/mixtral-8x7b-32768',        label: 'Mixtral 8x7B',         provider: 'groq' },

  // OpenAI
  { id: 'openai/gpt-4.1',                 label: 'GPT-4.1',              provider: 'openai' },
  { id: 'openai/gpt-4.1-mini',            label: 'GPT-4.1 Mini',         provider: 'openai' },
  { id: 'openai/gpt-4o',                  label: 'GPT-4o',               provider: 'openai' },
  { id: 'openai/gpt-4o-mini',             label: 'GPT-4o Mini',          provider: 'openai' },

  // Google Gemini
  { id: 'gemini/gemini-2.5-pro',          label: 'Gemini 2.5 Pro',       provider: 'gemini' },
  { id: 'gemini/gemini-2.5-flash',        label: 'Gemini 2.5 Flash',     provider: 'gemini' },
  { id: 'gemini/gemini-2.0-flash',        label: 'Gemini 2.0 Flash',     provider: 'gemini' },

  // Anthropic Claude
  { id: 'claude/claude-opus-4-8',         label: 'Claude Opus 4.8',      provider: 'claude' },
  { id: 'claude/claude-sonnet-4-6',       label: 'Claude Sonnet 4.6',    provider: 'claude' },
  { id: 'claude/claude-haiku-4-5',        label: 'Claude Haiku 4.5',     provider: 'claude' },

  // Sarvam AI
  { id: 'sarvam/sarvam-m',                label: 'Sarvam M',             provider: 'sarvam' },
];

const PROVIDER_COLORS: Record<ModelOption['provider'], string> = {
  groq:   '#f97316',
  openai: '#10b981',
  gemini: '#3b82f6',
  claude: '#a78bfa',
  sarvam: '#f472b6',
};

interface ChatInputProps {
  onSendMessage: (content: string, modelId?: string, attachments?: ChatAttachment[]) => void;
  disabled?: boolean;
}

interface PdfAttachment {
  file_id: string;
  filename: string;
}

export const ChatInput: React.FC<ChatInputProps> = ({ onSendMessage, disabled }) => {
  const [message, setMessage] = useState('');
  const [isLinkModalOpen, setIsLinkModalOpen] = useState(false);
  const [models, setModels] = useState<ModelOption[]>(MODEL_OPTIONS);
  const [selectedModel, setSelectedModel] = useState<ModelOption>(MODEL_OPTIONS[0]);
  const [isModelDropdownOpen, setIsModelDropdownOpen] = useState(false);
  const [pdfAttachments, setPdfAttachments] = useState<PdfAttachment[]>([]);
  const [linkAttachments, setLinkAttachments] = useState<string[]>([]);
  const [isUploading, setIsUploading] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Fetch available models from backend on mount
  useEffect(() => {
    chatApi.listModels()
      .then((fetched) => {
        const mapped = fetched.map((m) => ({
          id: m.id,
          label: m.label,
          provider: m.provider as ModelOption['provider'],
        }));
        if (mapped.length > 0) {
          setModels(mapped);
          setSelectedModel(mapped[0]);
        }
      })
      .catch(() => {
        // Fallback: keep using hardcoded MODEL_OPTIONS
      });
  }, []);

  // Close dropdown on outside click
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setIsModelDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleSend = () => {
    if (disabled) return;
    if (!message.trim() && pdfAttachments.length === 0 && linkAttachments.length === 0) return;

    // Build attachments array
    const allAttachments: ChatAttachment[] = [
      ...pdfAttachments.map((p) => ({
        type: 'pdf' as const,
        file_id: p.file_id,
        filename: p.filename,
      })),
      ...linkAttachments.map((url) => ({
        type: 'link' as const,
        url,
      })),
    ];

    onSendMessage(
      message.trim(),
      selectedModel.id,
      allAttachments.length > 0 ? allAttachments : undefined,
    );

    // Clear inputs
    setMessage('');
    setPdfAttachments([]);
    setLinkAttachments([]);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handlePdfUpload = () => {
    fileInputRef.current?.click();
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;

    const file = files[0];
    setIsUploading(true);
    try {
      const result = await chatApi.upload(file);
      setPdfAttachments((prev) => [
        ...prev,
        { file_id: result.file_id, filename: result.filename },
      ]);
    } catch (err) {
      console.error('PDF upload failed:', err);
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleAttachLink = (url: string) => {
    setLinkAttachments((prev) => [...prev, url]);
  };

  const removePdf = (index: number) => {
    setPdfAttachments((prev) => prev.filter((_, i) => i !== index));
  };

  const removeLink = (index: number) => {
    setLinkAttachments((prev) => prev.filter((_, i) => i !== index));
  };

  const hasAttachments = pdfAttachments.length > 0 || linkAttachments.length > 0;

  return (
    <>
      <div className="chat-input-container">
        <div className="chat-input-wrapper">
          <input
            type="text"
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask anything based on your knowledge base..."
            className="chat-input-field"
          />

          {/* Attachment chips */}
          {hasAttachments && (
            <div className="chat-attachments">
              {pdfAttachments.map((pdf, i) => (
                <span key={`pdf-${i}`} className="attachment-chip attachment-chip--pdf">
                  <FileText size={13} />
                  <span className="attachment-chip-label">{pdf.filename}</span>
                  <button className="attachment-chip-remove" onClick={() => removePdf(i)}>
                    <X size={12} />
                  </button>
                </span>
              ))}
              {linkAttachments.map((url, i) => (
                <span key={`link-${i}`} className="attachment-chip attachment-chip--link">
                  <Link2 size={13} />
                  <span className="attachment-chip-label">
                    {url.length > 40 ? url.slice(0, 38) + '…' : url}
                  </span>
                  <button className="attachment-chip-remove" onClick={() => removeLink(i)}>
                    <X size={12} />
                  </button>
                </span>
              ))}
            </div>
          )}
        </div>
        <div className="chat-input-actions">
          <div className="chat-input-left-actions">
            {/* PDF Upload (Pin icon) */}
            <button
              className="chat-action-btn"
              onClick={handlePdfUpload}
              title="Upload PDF"
              aria-label="Upload PDF"
              disabled={isUploading}
            >
              <Paperclip size={18} />
            </button>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf"
              onChange={handleFileChange}
              style={{ display: 'none' }}
            />

            {/* Link Attach */}
            <button
              className="chat-action-btn"
              onClick={() => setIsLinkModalOpen(true)}
              title="Attach Link"
              aria-label="Attach Link"
            >
              <Link size={18} />
            </button>

            {/* Model Selector */}
            <div className="model-selector-wrapper" ref={dropdownRef}>
              <button
                className="model-selector"
                onClick={() => setIsModelDropdownOpen((v) => !v)}
              >
                <span
                  className="model-dot"
                  style={{ background: PROVIDER_COLORS[selectedModel.provider] }}
                />
                {selectedModel.label}
                <ChevronDown size={14} className={isModelDropdownOpen ? 'chevron-open' : ''} />
              </button>

              {isModelDropdownOpen && (
                <div className="model-dropdown">
                  {(['groq', 'openai', 'gemini', 'claude', 'sarvam'] as const).map((provider) => {
                    const providerModels = models.filter((m) => m.provider === provider);
                    if (!providerModels.length) return null;
                    return (
                      <div key={provider} className="model-group">
                        <div className="model-group-label">
                          <span className="model-dot" style={{ background: PROVIDER_COLORS[provider] }} />
                          {provider.charAt(0).toUpperCase() + provider.slice(1)}
                        </div>
                        {providerModels.map((m) => (
                          <button
                            key={m.id}
                            className={`model-option ${m.id === selectedModel.id ? 'model-option--active' : ''}`}
                            onClick={() => {
                              setSelectedModel(m);
                              setIsModelDropdownOpen(false);
                            }}
                          >
                            {m.label}
                          </button>
                        ))}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>

          <button className="send-btn" onClick={handleSend} disabled={disabled || (!message.trim() && !hasAttachments)}>
            <Send size={16} />
            {disabled ? 'Sending…' : 'Send'}
          </button>
        </div>
        <p className="chat-disclaimer">
          RAG Assistant may make mistakes. Verify important information.
        </p>
      </div>

      <AttachLinkModal
        isOpen={isLinkModalOpen}
        onClose={() => setIsLinkModalOpen(false)}
        onAttach={handleAttachLink}
      />
    </>
  );
};
