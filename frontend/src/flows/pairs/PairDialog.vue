<!-- One pair: both members' pages, and how far the families are. -->
<template>
  <v-dialog v-model="open" max-width="480" :persistent="busy" :aria-label="title">
    <form class="vb-dialog" @submit.prevent="save">
      <h2>{{ title }}</h2>
      <p>{{ t('pairs.sentOn', { name: pair.sender.name, date: day(pair.created_at) }) }}</p>
      <ul class="vb-list">
        <li v-for="person in [pair.sender, pair.recipient]" :key="person.profile_id">
          <router-link class="vb-link" :to="`/members/${person.profile_id}`">{{ t('payments.openMember', { name: person.name }) }}</router-link>
        </li>
      </ul>
      <template v-if="mayMove">
        <RadioCards v-model="place" class="where" :label="t('pairs.where')" :options="places" />
        <TextField v-model="note" :label="t('payments.note')" :placeholder="t(`pairs.example.${place}`)" maxlength="200" autocomplete="off" />
        <p>{{ t(place === 'fixed' ? 'pairs.fixedText' : 'pairs.onlyStaff') }}</p>
      </template>
      <p v-else-if="pair.place === 'waiting'">{{ t('pairs.waitingText') }}</p>
      <p v-if="failed" class="error" role="alert">{{ t('member.failed') }}</p>
      <div class="vb-pair">
        <v-btn variant="outlined" color="primary" :disabled="busy" @click="open = false">
          {{ t(mayMove ? 'member.cancel' : 'member.close') }}
        </v-btn>
        <v-btn v-if="mayMove" type="submit" color="primary" :loading="busy">{{ t('settings.save') }}</v-btn>
      </div>
    </form>
  </v-dialog>
</template>

<script lang="ts" setup>
import { computed, ref, watch } from 'vue'
import { useQueryClient } from '@tanstack/vue-query'
import { useI18n } from 'vue-i18n'
import { pairsApi, type Pair, type PairPlace } from '@/api/pairs'
import RadioCards from '@/design/RadioCards.vue'
import TextField from '@/design/TextField.vue'
import { useDates } from '@/design/useDates'

const props = defineProps<{ pair: Pair; isOld: boolean }>()
const open = defineModel<boolean>({ required: true })
const { t } = useI18n()
const { day } = useDates()
const queries = useQueryClient()

const title = computed(() =>
  t('pairs.and', { one: props.pair.sender.name, two: props.pair.recipient.name }),
)
const mayMove = computed(() => props.pair.place !== 'waiting' && !props.isOld)
const places = computed(() =>
  (['accepted', 'meeting', 'fixed'] as const).map((value) => ({ value, title: t(`pairs.place.${value}`) })),
)

const place = ref<PairPlace>('accepted')
const note = ref('')
const busy = ref(false)
const failed = ref(false)
watch(
  open,
  (isOpen) => {
    if (!isOpen) return
    place.value = props.pair.place
    note.value = props.pair.note ?? ''
    failed.value = false
  },
  { immediate: true },
)

async function save() {
  busy.value = true
  failed.value = false
  try {
    await pairsApi.move(props.pair.id, place.value, note.value.trim())
    await queries.invalidateQueries({ queryKey: ['pairs'] })
    open.value = false
  } catch {
    failed.value = true
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
form {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 24px 20px 20px;
  border-radius: 16px;
  background: #ffffff;
  color: var(--vb-text);
  font-size: 16px;
  line-height: 1.5;
  overflow-y: auto;
}

h2 {
  margin: 0;
  font-size: 21px;
  line-height: 1.3;
  overflow-wrap: anywhere;
}

p {
  margin: 0;
}

li a {
  display: inline-flex;
  align-items: center;
  min-height: 44px;
}

.where :deep(legend) {
  margin-bottom: 6px;
  font-size: 16px;
  font-weight: 600;
}

.error {
  color: var(--vb-rose);
  font-weight: 600;
}
</style>
