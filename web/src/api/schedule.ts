export interface Lesson {
  subject: string
  room: string
  start: string
  end: string
  subgroup: number | null
}

export interface Schedule {
  group: string
  date: string
  lessons: Lesson[]
  freshness: 'fresh' | 'partial' | 'stale' | 'offline'
}

export async function fetchSchedule(group: string, date: string): Promise<Schedule> {
  const query = new URLSearchParams({ group, date })
  const response = await fetch(`/api/schedule?${query}`)
  if (!response.ok) throw new Error('Расписание сейчас недоступно.')
  return response.json()
}
