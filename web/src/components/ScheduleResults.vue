<script setup lang="ts">
import type { Schedule } from '../api/schedule'
import LessonRow from './LessonRow.vue'

const { schedule } = defineProps<{ schedule: Schedule }>()

const dateFormat = new Intl.DateTimeFormat('ru-RU', {
  weekday: 'long',
  day: 'numeric',
  month: 'long',
  year: 'numeric',
})

const freshnessMessages: Record<Schedule['freshness'], string> = {
  fresh: '',
  cached: 'Показан сохранённый снимок. Проверяем обновления.',
  partial: 'Часть расписания сейчас недоступна.',
  stale: 'Сайт недоступен. Показан последний сохранённый результат.',
  offline: 'Показано расписание из локального снимка.',
}
function emptyMessage() {
  return schedule.freshness === 'partial'
    ? 'Занятия на эту дату не удалось подтвердить.'
    : 'В расписании на эту дату занятий нет.'
}
</script>

<template>
  <section aria-labelledby="schedule-heading">
    <div class="date-heading">
      <h2 id="schedule-heading">Группа {{ schedule.group }}</h2>
      <time :datetime="schedule.date">
        {{ dateFormat.format(new Date(schedule.date + 'T00:00:00')) }}
      </time>
    </div>
    <p v-if="freshnessMessages[schedule.freshness]" class="notice">
      {{ freshnessMessages[schedule.freshness] }}
    </p>
    <ul v-if="schedule.lessons.length" class="lessons">
      <LessonRow v-for="(lesson, index) in schedule.lessons" :key="index" :lesson="lesson" />
    </ul>
    <p v-else class="empty">{{ emptyMessage() }}</p>
  </section>
</template>

<style scoped>
.date-heading {
  margin-top: 1.5rem;
}
h2 {
  margin: 0;
  font-size: 1.25rem;
}
time,
.empty {
  color: var(--muted);
}
time {
  font-size: 0.95rem;
}

.lessons {
  list-style: none;
  padding: 0;
  background: white;
  border: 1px solid var(--border);
  border-radius: 0.75rem;
}

.lessons > * + * {
  border-top: 1px solid var(--border);
}
</style>
