import { AppSidebar } from '../AppSidebar/AppSidebar'

interface ProfessorSidebarProps {
  activeItem: 'inicio' | 'turmas'
}

export function ProfessorSidebar({ activeItem }: ProfessorSidebarProps) {
  return <AppSidebar role="professor" activeItem={activeItem} />
}