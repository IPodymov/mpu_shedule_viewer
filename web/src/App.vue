<script setup lang="ts">
import { ref } from 'vue'

interface Lesson {
  subject: string
  room: string
  start: string
  end: string
  subgroup: number | null
}

interface Schedule {
  group: string
  date: string
  lessons: Lesson[]
  freshness: 'fresh' | 'partial' | 'stale' | 'offline'
}

const today = new Date()
const localDate = new Date(today.getTime() - today.getTimezoneOffset() * 60_000)
const group = ref('')
const day = ref(localDate.toISOString().slice(0, 10))
const schedule = ref<Schedule>()
const error = ref('')
const loading = ref(false)

const freshnessMessages = {
  fresh: '',
  partial: 'Часть расписания сейчас недоступна.',
  stale: 'Сайт недоступен. Показан последний сохранённый результат.',
  offline: 'Показано расписание из локального снимка.',
}

async function loadSchedule() {
  const name = group.value.trim()
  if (!name || !day.value) {
    error.value = 'Укажите группу и дату.'
    return
  }

  error.value = ''
  schedule.value = undefined
  loading.value = true
  const query = new URLSearchParams({ group: name, date: day.value })
  try {
    const response = await fetch(`/api/schedule?${query}`)
    if (!response.ok) {
      error.value = 'Расписание сейчас недоступно.'
      return
    }
    schedule.value = await response.json() as Schedule
  } catch {
    error.value = 'Не удалось загрузить расписание.'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <main>
    <h1>Расписание занятий</h1>
    <form @submit.prevent="loadSchedule">
      <label>
        Группа
        <input v-model="group" required placeholder="261-12" />
      </label>
      <label>
        Дата
        <input v-model="day" type="date" required />
      </label>
      <button :disabled="loading">{{ loading ? 'Загрузка…' : 'Показать' }}</button>
    </form>

    <p v-if="error" role="alert">{{ error }}</p>
    <section v-if="schedule" aria-live="polite">
      <h2>{{ schedule.group }} · {{ new Date(schedule.date + 'T00:00:00').toLocaleDateString('ru-RU') }}</h2>
      <p v-if="freshnessMessages[schedule.freshness]">{{ freshnessMessages[schedule.freshness] }}</p>
      <p v-if="!schedule.lessons.length">
        {{ schedule.freshness === 'partial' ? 'Занятия на эту дату не удалось подтвердить.' : 'На эту дату занятий в расписании нет.' }}
      </p>
      <ul v-else>
        <li v-for="(lesson, index) in schedule.lessons" :key="index">
          <span class="time">{{ lesson.start }}–{{ lesson.end }}</span>
          <div>
            <strong>{{ lesson.subject }}</strong>
            <div class="details">Кабинет {{ lesson.room }}<span v-if="lesson.subgroup"> · Подгруппа {{ lesson.subgroup }}</span></div>
          </div>
        </li>
      </ul>
    </section>
  </main>
</template>
