<!-- Two parts next to each other, or one below the other where they do not fit. -->
<template>
  <div class="both">
    <div class="first"><slot name="first" /></div>
    <div class="second"><slot /></div>
  </div>
</template>

<style scoped>
.both {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  gap: 28px;
}

.both > div {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}

.first {
  flex: 1 1 280px;
}

.second {
  flex: 1.6 1 360px;
}

@media (max-width: 440px) {
  .both > div {
    flex-basis: 100%;
  }
}
</style>
