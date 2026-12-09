<script setup lang="ts">
import type { Lesson } from '../api/schedule'

defineProps<{ lesson: Lesson }>()
</script>

<template>
  <li>
    <span class="time">{{ lesson.start }}–{{ lesson.end }}</span>
    <div class="lesson">
      <strong>{{ lesson.subject }}</strong>
      <div class="details">
        <span>Кабинет {{ lesson.room }}</span>
        <span v-if="lesson.subgroup"> · Подгруппа {{ lesson.subgroup }}</span>
      </div>
    </div>
  </li>
</template>

<style scoped>
li {
  display: grid;
  grid-template-columns: 7rem minmax(0, 1fr);
  gap: 0.75rem;
  padding: 0.9rem 1rem;
}

.time {
  color: var(--primary);
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}
.lesson {
  overflow-wrap: anywhere;
}
.details {
  margin-top: 0.15rem;
  color: var(--muted);
  font-size: 0.9rem;
}

@media (max-width: 32rem) {
  li {
    grid-template-columns: minmax(0, 1fr);
    gap: 0.2rem;
  }
}
</style>
