/** Mock data returned by the KB workflow steps */

export interface SubTopic {
  id: string;
  name: string;
  category: 'basic' | 'intermediate' | 'professional';
  selected: boolean;
  isUserSuggestion?: boolean;
}

export interface Domain {
  id: string;
  name: string;
  selected: boolean;
  isUserSuggestion?: boolean;
}

export interface SourceLink {
  id: string;
  url: string;
  type: 'web' | 'pdf';
  selected: boolean;
  isUserSuggestion?: boolean;
}

export const mockSubTopics: SubTopic[] = [
  { id: 'st1', name: 'Deep Learning', category: 'basic', selected: false },
  { id: 'st2', name: 'Natural Language Processing', category: 'basic', selected: false },
  { id: 'st3', name: 'Computer Vision', category: 'basic', selected: false },
  { id: 'st4', name: 'Supervised Learning', category: 'basic', selected: false },
  { id: 'st5', name: 'Reinforcement Learning', category: 'intermediate', selected: false },
  { id: 'st6', name: 'Transfer Learning', category: 'intermediate', selected: false },
  { id: 'st7', name: 'Generative AI', category: 'intermediate', selected: false },
  { id: 'st8', name: 'Model Optimization', category: 'intermediate', selected: false },
  { id: 'st9', name: 'Neural Architecture Search', category: 'professional', selected: false },
  { id: 'st10', name: 'Federated Learning', category: 'professional', selected: false },
];

export const mockDomains: Domain[] = [
  { id: 'd1', name: 'wikipedia.org', selected: false },
  { id: 'd2', name: 'scholar.google.com', selected: false },
  { id: 'd3', name: 'researchgate.net', selected: false },
  { id: 'd4', name: 'jstor.org', selected: false },
  { id: 'd5', name: 'springer.com', selected: false },
  { id: 'd6', name: 'elsevier.com', selected: false },
  { id: 'd7', name: 'nature.com', selected: false },
  { id: 'd8', name: 'arxiv.org', selected: false },
];

export const mockLinks: SourceLink[] = [
  { id: 'l1', url: 'https://en.wikipedia.org/wiki/Machine_learning', type: 'web', selected: false },
  { id: 'l2', url: 'https://scholar.google.com/ml-overview', type: 'web', selected: false },
  { id: 'l3', url: 'https://arxiv.org/abs/2301.00001', type: 'web', selected: false },
  { id: 'l4', url: 'https://www.nature.com/articles/s41586-ml', type: 'web', selected: false },
  { id: 'l5', url: 'https://arxiv.org/pdf/2301.00001.pdf', type: 'pdf', selected: false },
  { id: 'l6', url: 'https://papers.nips.cc/deep-learning-survey.pdf', type: 'pdf', selected: false },
  { id: 'l7', url: 'https://cs229.stanford.edu/notes.pdf', type: 'pdf', selected: false },
];

export const buildSteps = [
  'Fetching content from selected sources...',
  'Parsing and cleaning documents...',
  'Chunking documents into segments...',
  'Generating vector embeddings...',
  'Indexing into vector store...',
  'Knowledge base ready!',
];
