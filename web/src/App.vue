<script setup lang="ts">
import { ref } from 'vue'
import { fetchSchedule, type Schedule } from './api/schedule'
import MobileAccessQr from './components/MobileAccessQr.vue'
import ScheduleFilters from './components/ScheduleFilters.vue'
import ScheduleResults from './components/ScheduleResults.vue'

const schedule = ref<Schedule>()
const error = ref('')
const loading = ref(false)

async function loadSchedule(group: string, date: string) {
  if (loading.value) return
  schedule.value = undefined

  if (!group || !date) {
    error.value = 'Укажите группу и дату.'
    return
  }

  error.value = ''
  loading.value = true
  try {
    schedule.value = await fetchSchedule(group, date)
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
      <div>
        <p class="campus">Ивантеевский филиал Московского Политеха</p>
        <h1>Расписание занятий</h1>
      </div>
      <MobileAccessQr />
    </header>

    <ScheduleFilters :loading="loading" @search="loadSchedule" />

    <div aria-live="polite">
      <p v-if="loading" class="notice" role="status">Загружаем расписание…</p>
      <p v-else-if="error" class="notice error" role="alert">{{ error }}</p>
      <ScheduleResults v-else-if="schedule" :schedule="schedule" />
    </div>
  </main>
</template>

<style scoped>
main {
  max-width: 46rem;
  margin-inline: auto;
  padding: clamp(1rem, 5vw, 3rem);
}

header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1.5rem;
  margin-bottom: 1.5rem;
}
.campus {
  margin: 0;
  color: var(--muted);
  font-size: 0.9rem;
}

h1 {
  margin: 0.25rem 0 0;
  font-size: clamp(2rem, 5vw, 3rem);
  line-height: 1.12;
  letter-spacing: -0.035em;
}
</style>
