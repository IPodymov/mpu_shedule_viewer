<template>
  <a class="mobile-access" href="https://mpu-schedule-viewer.onrender.com/">
    <span class="qr-code" aria-hidden="true"></span>
    <span>Открыть на телефоне</span>
  </a>
</template>

<style scoped>
.mobile-access {
  display: none;
}

@media (min-width: 64rem) and (hover: hover) and (pointer: fine) {
  .mobile-access {
    display: grid;
    justify-items: center;
    align-content: center;
    flex-shrink: 0;
    gap: 0.25rem;
    padding: 0.25rem 0.75rem 0.65rem;
    border: 1px solid var(--border);
    border-radius: 0.75rem;
    background: white;
    color: var(--primary);
    font-size: 0.85rem;
    font-weight: 600;
    text-underline-offset: 0.2em;
  }

  .qr-code {
    display: block;
    width: 148px;
    height: 148px;
    background: url('/site-qr.png') center / contain no-repeat;
  }
}
</style>
