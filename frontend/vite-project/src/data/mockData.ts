import type { Project } from '../shared/types';

const today = new Date();
const earlier = new Date(today.getTime() - 7 * 24 * 60 * 60 * 1000);

export const mockProjects: Project[] = [
  {
    id: 'p1',
    name: 'RAG Architecture Overview',
    subtitle: 'How does vector search work?',
    createdAt: today,
    chats: [
      {
        id: 'c1',
        projectId: 'p1',
        title: 'RAG Architecture Overview',
        createdAt: today,
        messages: [
          {
            id: 'm1',
            role: 'assistant',
            content:
              "Hello! I'm your RAG-powered AI assistant. I can answer questions based on the knowledge base you build using the workflow on the right. Start by entering a topic to build your knowledge base, or ask me anything!",
            timestamp: new Date(today.getTime() - 60000 * 5),
          },
          {
            id: 'm2',
            role: 'user',
            content: 'What is Retrieval-Augmented Generation?',
            timestamp: new Date(today.getTime() - 60000 * 4),
          },
          {
            id: 'm3',
            role: 'assistant',
            content: `**Retrieval-Augmented Generation (RAG)** is a technique that enhances large language models by combining them with an external knowledge retrieval system.

**How it works:**

1. **Indexing** — Documents are chunked, embedded into vectors, and stored in a vector database

2. **Retrieval** — When a query comes in, relevant chunks are found using semantic similarity search

3. **Generation** — The LLM generates a response using both its training knowledge and the retrieved context

**Key benefits:**
- Reduces hallucinations by grounding responses in real documents
- Allows models to access up-to-date or domain-specific information
- Provides traceable sources for generated answers
- Cost-effective compared to fine-tuning`,
            timestamp: new Date(today.getTime() - 60000 * 3),
          },
        ],
      },
      {
        id: 'c1b',
        projectId: 'p1',
        title: 'Vector search deep dive',
        createdAt: today,
        messages: [
          {
            id: 'm1b',
            role: 'user',
            content: 'How does vector similarity search work?',
            timestamp: new Date(today.getTime() - 60000 * 2),
          },
          {
            id: 'm2b',
            role: 'assistant',
            content: 'Vector similarity search works by converting text into high-dimensional numerical vectors (embeddings) and then finding the closest vectors using distance metrics like cosine similarity or Euclidean distance.',
            timestamp: new Date(today.getTime() - 60000),
          },
        ],
      },
    ],
  },
  {
    id: 'p2',
    name: 'LLM Comparison Guide',
    subtitle: 'Which model is best for...',
    createdAt: today,
    chats: [
      {
        id: 'c2',
        projectId: 'p2',
        title: 'Model comparison',
        createdAt: today,
        messages: [
          {
            id: 'm4',
            role: 'user',
            content: 'Compare GPT-4 and Claude for RAG applications.',
            timestamp: new Date(today.getTime() - 60000 * 2),
          },
          {
            id: 'm5',
            role: 'assistant',
            content:
              'Both GPT-4 and Claude are excellent choices for RAG applications. GPT-4 excels at complex reasoning tasks while Claude offers longer context windows and strong instruction following.',
            timestamp: new Date(today.getTime() - 60000),
          },
        ],
      },
    ],
  },
  {
    id: 'p3',
    name: 'Embeddings Deep Dive',
    subtitle: 'Tell me about sentence embeddings',
    createdAt: earlier,
    chats: [
      {
        id: 'c3',
        projectId: 'p3',
        title: 'Sentence embeddings',
        createdAt: earlier,
        messages: [
          {
            id: 'm6',
            role: 'user',
            content: 'What are sentence embeddings?',
            timestamp: earlier,
          },
          {
            id: 'm7',
            role: 'assistant',
            content:
              'Sentence embeddings are dense vector representations of sentences that capture their semantic meaning in a high-dimensional space.',
            timestamp: earlier,
          },
        ],
      },
    ],
  },
  {
    id: 'p4',
    name: 'Prompt Engineering Tips',
    subtitle: 'Chain of thought prompting...',
    createdAt: earlier,
    chats: [
      {
        id: 'c4',
        projectId: 'p4',
        title: 'Chain of thought',
        createdAt: earlier,
        messages: [
          {
            id: 'm8',
            role: 'user',
            content: 'Explain chain of thought prompting.',
            timestamp: earlier,
          },
          {
            id: 'm9',
            role: 'assistant',
            content:
              'Chain of thought prompting encourages the model to break down complex problems into intermediate reasoning steps, leading to more accurate and explainable outputs.',
            timestamp: earlier,
          },
        ],
      },
    ],
  },
  {
    id: 'p5',
    name: 'Vector Store Comparison',
    subtitle: 'Pinecone vs Chroma vs Weaviate',
    createdAt: earlier,
    chats: [
      {
        id: 'c5',
        projectId: 'p5',
        title: 'Vector DB comparison',
        createdAt: earlier,
        messages: [
          {
            id: 'm10',
            role: 'user',
            content: 'Compare Pinecone, Chroma, and Weaviate.',
            timestamp: earlier,
          },
          {
            id: 'm11',
            role: 'assistant',
            content:
              'Each vector database has its strengths: Pinecone offers managed infrastructure, Chroma is great for local development, and Weaviate provides rich filtering and hybrid search capabilities.',
            timestamp: earlier,
          },
        ],
      },
    ],
  },
];
