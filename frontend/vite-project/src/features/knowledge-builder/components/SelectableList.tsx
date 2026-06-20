import React, { useState } from 'react';
import { Plus, Globe, FileText, ExternalLink } from 'lucide-react';

interface SelectableItem {
  id: string;
  name: string;
  selected: boolean;
  isUserSuggestion?: boolean;
  category?: string;
  type?: 'web' | 'pdf';
}

interface SelectableListProps {
  items: SelectableItem[];
  onToggle: (id: string) => void;
  onSelectAll: () => void;
  onSelectNone: () => void;
  onAdd: (value: string) => void;
  suggestPlaceholder: string;
  showIcon?: 'globe' | 'none';
  groupByCategory?: boolean;
  groupByType?: boolean;
  categories?: { key: string; label: string }[];
}

export const SelectableList: React.FC<SelectableListProps> = ({
  items,
  onToggle,
  onSelectAll,
  onSelectNone,
  onAdd,
  suggestPlaceholder,
  showIcon = 'none',
  groupByCategory = false,
  groupByType = false,
  categories,
}) => {
  const [suggestion, setSuggestion] = useState('');

  const handleAdd = () => {
    if (suggestion.trim()) {
      onAdd(suggestion.trim());
      setSuggestion('');
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') handleAdd();
  };

  const selectedCount = items.filter((i) => i.selected).length;

  const renderItem = (item: SelectableItem) => (
    <label key={item.id} className="kb-item">
      <input
        type="checkbox"
        checked={item.selected}
        onChange={() => onToggle(item.id)}
        className="kb-checkbox"
      />
      {showIcon === 'globe' && (
        <span className="kb-item-icon">
          {item.type === 'pdf' ? <FileText size={13} /> : <Globe size={13} />}
        </span>
      )}
      <span className={`kb-item-text ${item.isUserSuggestion ? 'kb-item-user' : ''}`}>
        {item.name}
      </span>
      {showIcon === 'globe' && item.name.startsWith('http') && (
        <button
          className="kb-open-link"
          title="Open in new tab"
          onClick={(e) => {
            e.preventDefault();
            e.stopPropagation();
            window.open(item.name, '_blank', 'noopener,noreferrer');
          }}
        >
          <ExternalLink size={13} />
        </button>
      )}
    </label>
  );

  const renderGrouped = () => {
    if (groupByCategory && categories) {
      // Group user suggestions separately at top
      const userItems = items.filter((i) => i.isUserSuggestion);
      return (
        <>
          {userItems.length > 0 && (
            <div className="kb-category-group">
              <div className="kb-category-label">Your Suggestions</div>
              {userItems.map(renderItem)}
            </div>
          )}
          {categories.map(({ key, label }) => {
            const catItems = items.filter((i) => i.category === key && !i.isUserSuggestion);
            if (catItems.length === 0) return null;
            return (
              <div key={key} className="kb-category-group">
                <div className="kb-category-label">{label}</div>
                {catItems.map(renderItem)}
              </div>
            );
          })}
        </>
      );
    }

    if (groupByType) {
      const userItems = items.filter((i) => i.isUserSuggestion);
      const webItems = items.filter((i) => i.type === 'web' && !i.isUserSuggestion);
      const pdfItems = items.filter((i) => i.type === 'pdf' && !i.isUserSuggestion);
      return (
        <>
          {userItems.length > 0 && (
            <div className="kb-category-group">
              <div className="kb-category-label">Your Suggestions</div>
              {userItems.map(renderItem)}
            </div>
          )}
          {webItems.length > 0 && (
            <div className="kb-category-group">
              <div className="kb-category-label">Web Links</div>
              {webItems.map(renderItem)}
            </div>
          )}
          {pdfItems.length > 0 && (
            <div className="kb-category-group">
              <div className="kb-category-label">PDF Documents</div>
              {pdfItems.map(renderItem)}
            </div>
          )}
        </>
      );
    }

    return items.map(renderItem);
  };

  return (
    <div className="kb-selectable">
      {/* Count + All / None */}
      <div className="kb-selectable-header">
        <span className="kb-count">{items.length} available</span>
        <div className="kb-bulk-actions">
          <button className="kb-link-btn" onClick={onSelectAll}>All</button>
          <span className="kb-separator">·</span>
          <button className="kb-link-btn" onClick={onSelectNone}>None</button>
        </div>
      </div>

      {/* Item List */}
      <div className="kb-item-list">
        {renderGrouped()}
      </div>

      {/* Suggest your own */}
      <div className="kb-suggest-section">
        <div className="kb-suggest-label">Suggest your own</div>
        <div className="kb-suggest-row">
          <input
            type="text"
            value={suggestion}
            onChange={(e) => setSuggestion(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={suggestPlaceholder}
            className="kb-suggest-input"
          />
          <button className="kb-suggest-add" onClick={handleAdd} disabled={!suggestion.trim()}>
            <Plus size={16} />
          </button>
        </div>
      </div>

      {/* Next button info */}
      <div className="kb-selected-count">
        {selectedCount} selected
      </div>
    </div>
  );
};
