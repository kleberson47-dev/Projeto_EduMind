import { useNavigate } from 'react-router-dom'

import type { UserRole } from '../../models/User'

import './AppSidebar.css'

export type SidebarItemKey = 'inicio' | 'turmas' | 'agenda' | 'atividades' | 'configuracoes'

interface SidebarItem {
  key: SidebarItemKey
  label: string
  icon: string
  path?: string
}

interface SidebarClassNames {
  root: string
  brand: string
  brandMark: string
  brandTitle: string
  brandSubtitle: string
  nav: string
  item: string
  icon: string
  assistant: string
  assistantTitle: string
  assistantCopy: string
}

interface SidebarConfig {
  brandMark: string
  subtitle: string
  assistantTitle: string
  assistantCopy: string
  classNames: SidebarClassNames
  items: SidebarItem[]
}

// Cada papel mantém o próprio visual: o que muda entre eles é a configuração, não a estrutura.
const SIDEBAR_CONFIG: Record<UserRole, SidebarConfig> = {
  professor: {
    brandMark: 'Ed',
    subtitle: 'Área do professor',
    assistantTitle: 'Assistente de Ensino IA',
    assistantCopy: 'Planeje aulas, crie atividades e apoie suas turmas.',
    classNames: {
      root: 'professor-sidebar',
      brand: 'professor-sidebar-brand',
      brandMark: 'professor-brand-mark',
      brandTitle: 'professor-brand-title',
      brandSubtitle: 'professor-brand-subtitle',
      nav: 'professor-sidebar-nav',
      item: 'professor-nav-item',
      icon: 'professor-nav-icon',
      assistant: 'professor-assistant-card',
      assistantTitle: 'professor-assistant-title',
      assistantCopy: 'professor-assistant-copy',
    },
    items: [
      { key: 'inicio', label: 'Início', icon: '▣', path: '/app/inicio_professor' },
      { key: 'turmas', label: 'Turmas', icon: '◫', path: '/app/turmas-professor' },
      { key: 'agenda', label: 'Agenda', icon: '◫' },
      { key: 'atividades', label: 'Atividades', icon: '≋' },
      { key: 'configuracoes', label: 'Configurações', icon: '⚙' },
    ],
  },
  aluno: {
    brandMark: '🔎',
    subtitle: 'Área do aluno',
    assistantTitle: 'Assistente de Estudos IA',
    assistantCopy: 'Tire dúvidas sobre suas disciplinas a qualquer momento.',
    classNames: {
      root: 'app-sidebar-aluno',
      brand: 'app-sidebar-aluno__brand',
      brandMark: 'app-sidebar-aluno__brand-mark',
      brandTitle: 'app-sidebar-aluno__brand-title',
      brandSubtitle: 'app-sidebar-aluno__brand-subtitle',
      nav: 'app-sidebar-aluno__nav',
      item: 'app-sidebar-aluno__item',
      icon: 'app-sidebar-aluno__icon',
      assistant: 'app-sidebar-aluno__assistant',
      assistantTitle: 'app-sidebar-aluno__assistant-title',
      assistantCopy: 'app-sidebar-aluno__assistant-copy',
    },
    items: [
      { key: 'inicio', label: 'Inicio', icon: '▣', path: '/app/inicio_aluno' },
      { key: 'turmas', label: 'Turmas', icon: '◫', path: '/app/turmas-aluno' },
      { key: 'agenda', label: 'Agenda', icon: '◫' },
      { key: 'atividades', label: 'Atividades', icon: '≋' },
      { key: 'configuracoes', label: 'Configurações', icon: '⚙' },
    ],
  },
}

interface AppSidebarProps {
  role: UserRole
  activeItem: SidebarItemKey
}

export function AppSidebar({ role, activeItem }: AppSidebarProps) {
  const navigate = useNavigate()
  const { brandMark, subtitle, assistantTitle, assistantCopy, classNames, items } =
    SIDEBAR_CONFIG[role]

  const createNavigationHandler = (path: string | undefined) => {
    if (path === undefined) {
      return undefined
    }

    return () => navigate(path)
  }

  return (
    <aside className={classNames.root}>
      <div className={classNames.brand} aria-label="Logo Edumind">
        <div className={classNames.brandMark}>{brandMark}</div>
        <div>
          <div className={classNames.brandTitle}>Edumind</div>
          <div className={classNames.brandSubtitle}>{subtitle}</div>
        </div>
      </div>

      <nav className={classNames.nav} aria-label="Menu lateral">
        {items.map((item) => (
          <button
            key={item.key}
            type="button"
            className={
              item.key === activeItem ? `${classNames.item} active` : classNames.item
            }
            onClick={createNavigationHandler(item.path)}
          >
            <span className={classNames.icon}>{item.icon}</span>
            <span>{item.label}</span>
          </button>
        ))}
      </nav>

      <div className={classNames.assistant}>
        <div className={classNames.assistantTitle}>{assistantTitle}</div>
        <div className={classNames.assistantCopy}>{assistantCopy}</div>
      </div>
    </aside>
  )
}
