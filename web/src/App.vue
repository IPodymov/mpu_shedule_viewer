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
const dateFormat = new Intl.DateTimeFormat('ru-RU', {
  weekday: 'long', day: 'numeric', month: 'long', year: 'numeric',
})

const freshnessMessages = {
  fresh: '',
  partial: 'Часть расписания сейчас недоступна.',
  stale: 'Сайт недоступен. Показан последний сохранённый результат.',
  offline: 'Показано расписание из локального снимка.',
}

function showExample() {
  group.value = '261-12'
  day.value = '2026-09-28'
  void loadSchedule()
}

async function loadSchedule() {
  if (loading.value) return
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
    <header>
      <p class="campus">Ивантеевский филиал Московского Политеха</p>
      <h1>Расписание занятий</h1>
    </header>

    <form class="filters" @submit.prevent="loadSchedule">
      <div class="fields">
        <label>
          Группа
          <input v-model="group" required placeholder="261-12" :disabled="loading" />
        </label>
        <label>
          Дата
          <input v-model="day" type="date" required :disabled="loading" />
        </label>
        <button type="submit" :disabled="loading">Показать</button>
      </div>
      <button class="example" type="button" :disabled="loading" @click="showExample">
        Открыть пример расписания
      </button>
    </form>

    <div aria-live="polite">
      <p v-if="loading" class="notice" role="status">Загружаем расписание…</p>
      <p v-else-if="error" class="notice error" role="alert">{{ error }}</p>
      <section v-else-if="schedule" aria-labelledby="schedule-heading">
        <div class="date-heading">
          <h2 id="schedule-heading">Группа {{ schedule.group }}</h2>
          <time :datetime="schedule.date">
            {{ dateFormat.format(new Date(schedule.date + 'T00:00:00')) }}
          </time>
        </div>
        <p v-if="freshnessMessages[schedule.freshness]" class="notice">
          {{ freshnessMessages[schedule.freshness] }}
        </p>
        <p v-if="!schedule.lessons.length" class="empty">
          {{ schedule.freshness === 'partial' ? 'Занятия на эту дату не удалось подтвердить.' : 'В расписании на эту дату занятий нет.' }}
        </p>
        <ul v-else class="lessons">
          <li v-for="(lesson, index) in schedule.lessons" :key="index">
            <span class="time">{{ lesson.start }}–{{ lesson.end }}</span>
            <div class="lesson">
              <strong>{{ lesson.subject }}</strong>
              <div class="details">
                Кабинет {{ lesson.room }}<span v-if="lesson.subgroup"> · Подгруппа {{ lesson.subgroup }}</span>
              </div>
            </div>
          </li>
        </ul>
      </section>
    </div>
  </main>
</template>
