<!-- C06: a list of members, checked first and then added a few at a time. -->
<template>
  <PageHeader
    :title="t(checked ? 'bulk.checkTitle' : 'bulk.title')"
    :subtitle="checked ? t('bulk.rows', { name: fileName, n: checked.rows.length }, checked.rows.length) : t('bulk.text')"
    :back="{ title: t('member.back'), to: '/members' }"
  />
  <div class="vb-page page">
    <InfoPanel v-if="isOld" late role="alert">
      <p>{{ t('bulk.old') }}</p>
      <div>
        <v-btn variant="outlined" color="primary" to="/admin/onboard-members">{{ t('bulk.oldOpen') }}</v-btn>
      </div>
    </InfoPanel>

    <template v-else-if="!checked">
      <InfoPanel :title="t('bulk.how')">
        <p>{{ t('bulk.columns') }}</p>
        <p>{{ t('bulk.save') }}</p>
        <div>
          <v-btn variant="outlined" color="primary" @click="download(SAMPLE, 'members-sample.csv')">
            {{ t('bulk.sample') }}
          </v-btn>
        </div>
      </InfoPanel>
      <p v-if="problem" class="problem" role="alert">{{ t(`bulk.${problem}`) }}</p>
      <div><FileButton :label="t('bulk.choose')" :accept="ACCEPT" :busy="checking" @chosen="check" /></div>
    </template>

    <template v-else-if="!importing">
      <dl>
        <div><dt>{{ t('bulk.ready') }}</dt><dd>{{ checked.ready }}</dd></div>
        <div><dt>{{ t('bulk.known') }}</dt><dd>{{ checked.known }}</dd></div>
        <div :class="{ late: checked.fix }"><dt>{{ t('bulk.fix') }}</dt><dd>{{ checked.fix }}</dd></div>
      </dl>
      <template v-if="toFix.length">
        <StaffTable :heads="[t('bulk.row'), t('members.name'), t('phone'), t('bulk.whatToFix')]">
          <StaffRow v-for="member in toFix.slice(0, SHOWN)" :key="member.row">
            <th scope="row" role="rowheader">{{ member.row }}</th>
            <td role="cell">{{ member.full_name || t('bulk.empty') }}</td>
            <td role="cell" class="end">{{ member.phone ?? member.email ?? t('bulk.empty') }}</td>
            <td role="cell" class="line">{{ t(`bulk.problem.${member.problem}`) }}</td>
          </StaffRow>
        </StaffTable>
        <p v-if="toFix.length > SHOWN">{{ t('bulk.more', { n: toFix.length - SHOWN }, toFix.length - SHOWN) }}</p>
      </template>
      <p v-if="problem" class="problem" role="alert">{{ t(`bulk.${problem}`) }}</p>
      <div class="buttons">
        <v-btn v-if="checked.ready" color="primary" size="large" @click="importAll">
          {{ t('bulk.import', { n: checked.ready }, checked.ready) }}
        </v-btn>
        <v-btn v-if="toFix.length" variant="outlined" color="primary" @click="downloadToFix">
          {{ t('bulk.download', { n: toFix.length }, toFix.length) }}
        </v-btn>
        <FileButton :label="t('bulk.chooseOther')" :accept="ACCEPT" :busy="checking" @chosen="check" />
      </div>
    </template>

    <template v-else-if="left.length">
      <v-progress-linear
        :model-value="(100 * (all - left.length)) / all"
        color="primary"
        height="10"
        rounded
        :aria-label="t('loading')"
      />
      <InfoPanel v-if="stopped" late role="alert">
        <p>{{ t('bulk.stopped', { done: added, all }) }}</p>
        <div><v-btn color="primary" @click="importAll">{{ t('bulk.goOn') }}</v-btn></div>
      </InfoPanel>
      <p v-else role="status">{{ t('bulk.adding', { done: added, all }) }}</p>
    </template>

    <template v-else>
      <div role="status"><h2>{{ t('bulk.done', { n: added }, added) }}</h2></div>
      <p>{{ t('bulk.next', { link }) }}</p>
      <InfoPanel v-if="refused.length" late :title="t('bulk.notAdded')">
        <p v-for="member in refused" :key="member.row">{{ t('bulk.row') }} {{ member.row }}: {{ member.full_name }}</p>
      </InfoPanel>
      <div class="buttons">
        <v-btn color="primary" to="/members">{{ t('members.title') }}</v-btn>
        <v-btn v-if="toFix.length" variant="outlined" color="primary" @click="downloadToFix">
          {{ t('bulk.download', { n: toFix.length }, toFix.length) }}
        </v-btn>
      </div>
    </template>
  </div>
</template>

<script lang="ts" setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { addingApi } from '@/api/adding'
import FileButton from '@/design/FileButton.vue'
import InfoPanel from '@/design/InfoPanel.vue'
import PageHeader from '@/design/PageHeader.vue'
import StaffRow from '@/design/StaffRow.vue'
import StaffTable from '@/design/StaffTable.vue'
import type { BulkCheck, ListedMember } from '@/types'
import { download, SAMPLE, toCsv } from './csv'

const ACCEPT = '.csv,text/csv'
const SHOWN = 50
// Few enough that the server also sends their emails within its time limit.
const AT_ONCE = 10
const CODES = ['columns_missing', 'no_rows', 'too_many_rows']

const { t } = useI18n()
const link = `${location.origin}/login`

const fileName = ref('')
const checked = ref<BulkCheck>()
const checking = ref(false)
const isOld = ref(false)
const problem = ref<string>()
const toFix = computed(() => checked.value?.rows.filter((r) => r.status === 'fix') ?? [])

async function check(file: File) {
  problem.value = undefined
  if (/\.(xlsx?|ods|numbers|pdf)$/i.test(file.name)) {
    problem.value = 'notCsv'
    return
  }
  checking.value = true
  try {
    const result = await addingApi.check(file)
    isOld.value = !result
    checked.value = result ?? undefined
    fileName.value = file.name
  } catch (error: any) {
    const code = error?.response?.data?.code
    problem.value = CODES.includes(code) ? code : 'failed'
  } finally {
    checking.value = false
  }
}

const downloadToFix = () =>
  download(toCsv(toFix.value, (m) => t(`bulk.problem.${m.problem}`)), 'members-to-fix.csv')

// ── Adding ────────────────────────────────────────────────────────────────────
const importing = ref(false)
const stopped = ref(false)
const left = ref<ListedMember[]>([])
const all = ref(0)
const added = ref(0)
const refused = ref<ListedMember[]>([])
let isGone = false

async function importAll() {
  if (!importing.value) {
    left.value = checked.value!.rows.filter((r) => r.status === 'ready')
    all.value = left.value.length
    importing.value = true
  }
  // The rows of a lost answer may have been added all the same.
  let again = stopped.value
  stopped.value = false
  while (left.value.length && !isGone) {
    const some = left.value.slice(0, AT_ONCE)
    try {
      const { rows } = await addingApi.addMany(toCsv(some))
      const isIn = (status: string) => status === 'created' || (again && status === 'skipped')
      const created = new Set(rows.filter((r) => isIn(r.status)).map((r) => r.row))
      again = false
      added.value += created.size
      refused.value.push(...some.filter((_, i) => !created.has(i + 1)))
    } catch {
      stopped.value = true
      return
    }
    left.value = left.value.slice(AT_ONCE)
  }
}
onBeforeUnmount(() => (isGone = true))
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: 18px;
  font-size: 16px;
  line-height: 1.5;
}

p {
  margin: 0;
}

.problem {
  color: var(--vb-rose);
  font-weight: 600;
}

dl {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 14px;
  margin: 0;
}

dl div {
  display: flex;
  flex-direction: column-reverse;
  justify-content: flex-end;
  padding: 14px 18px;
  border-radius: 16px;
  background: var(--vb-pale);
}

dd {
  margin: 0;
  color: var(--vb-deep);
  font-size: 32px;
  line-height: 1.2;
  font-weight: 700;
}

.late {
  background: var(--vb-rose-pale);
}

.late dd {
  color: var(--vb-rose);
}

.buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
</style>
