import { defineConfig } from 'vitepress'

// VitePress site config. The content root is `docs/` (this file lives in
// `docs/.vitepress/`). The Markdown files under `docs/**` remain the single
// source of truth; this site is an optional derived view (ADR-0005).

export default defineConfig({
  lang: 'en-US',
  title: 'Atalanta',
  description: 'Documentation center for the Atalanta x86-64 kernel',
  cleanUrls: true,
  // docs/** links to files outside the site root (AGENTS.md, kernel/*.mtm,
  // tools/*.py, .ai/*) are valid in the repository but not site pages; the
  // authoritative Markdown remains the source of truth (ADR-0005).
  ignoreDeadLinks: true,
  themeConfig: {
    nav: [
      { text: 'Getting Started', link: '/getting-started' },
      { text: 'Project', link: '/charter' },
      { text: 'Decisions', link: '/adr/README' },
      { text: 'Operations', link: '/operations' },
      { text: 'Plan', link: '/plan/roadmap' },
      { text: 'Status', link: '/development-status' }
    ],
    sidebar: [
      { text: 'Getting Started', link: '/getting-started' },
      {
        text: 'Project',
        items: [
          { text: 'Documentation Index', link: '/index' },
          { text: 'Charter', link: '/charter' },
          { text: 'Glossary', link: '/glossary' },
          { text: 'Requirements', link: '/requirements' },
          { text: 'Roles', link: '/roles' }
        ]
      },
      {
        text: 'Design',
        items: [
          { text: 'High-Level Design', link: '/high-level-design' },
          { text: 'Technology Selection', link: '/technology-selection' },
          { text: 'C Coding Style', link: '/c-coding-style' }
        ]
      },
      {
        text: 'Quality',
        items: [
          { text: 'Testing', link: '/testing' },
          { text: 'Traceability', link: '/traceability' },
          { text: 'Security & Privacy', link: '/security-privacy' }
        ]
      },
      { text: 'Operations', link: '/operations' },
      {
        text: 'Decisions (ADRs)',
        items: [
          { text: 'ADR Index', link: '/adr/README' },
          { text: 'ADR-0001 Document-Driven Development', link: '/adr/0001-document-driven-development' },
          { text: 'ADR-0002 First Kernel Boot Contract', link: '/adr/0002-first-kernel-boot-contract' },
          { text: 'ADR-0003 Host Build Scope', link: '/adr/0003-host-build-scope-windows-first' },
          { text: 'ADR-0004 Boot Panic Protocol', link: '/adr/0004-boot-panic-protocol' },
          { text: 'ADR-0005 Documentation Site', link: '/adr/0005-documentation-site-vitepress' }
        ]
      },
      {
        text: 'Plan & Process',
        items: [
          { text: 'Roadmap', link: '/plan/roadmap' },
          { text: 'Risks', link: '/plan/risks' },
          { text: 'AI Workflow', link: '/process/ai-workflow' },
          { text: 'Task Card', link: '/process/task-card' },
          { text: 'Definition of Ready', link: '/process/definition-of-ready' },
          { text: 'Definition of Done', link: '/process/definition-of-done' },
          { text: 'TDD Policy', link: '/process/tdd-policy' },
          { text: 'Document Versioning', link: '/process/document-versioning' },
          { text: 'Notification Protocol', link: '/process/notification-protocol' },
          { text: 'Session Handoff', link: '/process/session-handoff' },
          { text: 'Change Control', link: '/process/change-control' },
          { text: 'Branching Strategy', link: '/process/branching-strategy' }
        ]
      },
      {
        text: 'Status & History',
        items: [
          { text: 'Development Status', link: '/development-status' },
          { text: 'Development Log', link: '/development-log' }
        ]
      },
      {
        text: 'Generated Views',
        items: [
          { text: 'Context Map', link: '/context-map' },
          { text: 'Test Cases', link: '/test-cases' }
        ]
      }
    ]
  }
})
