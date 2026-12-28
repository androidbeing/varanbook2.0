<template>
  <div>
    <!-- ── SUPER ADMIN DASHBOARD ──────────────────────────────────────────── -->
    <template v-if="auth.isSuperAdmin">
      <v-row class="mb-6">
        <v-col>
          <v-card color="primary" rounded="xl" class="pa-6">
            <div class="d-flex align-center flex-wrap ga-4">
              <v-icon size="48" class="opacity-75">mdi-shield-crown</v-icon>
              <div>
                <h1 class="text-h5 font-weight-bold">Super Admin Console</h1>
                <p class="text-body-2 opacity-80 mb-0">
                  Manage matrimonial centres and platform-wide settings.
                </p>
              </div>
            </div>
          </v-card>
        </v-col>
      </v-row>

      <!-- Stat Cards -->
      <v-row class="mb-4">
        <v-col cols="12" sm="6" lg="3">
          <v-card rounded="xl" color="blue" variant="tonal">
            <v-card-text class="d-flex align-center ga-4 pa-5">
              <v-icon color="blue" size="36">mdi-office-building-cog</v-icon>
              <div>
                <p class="text-body-2 text-medium-emphasis mb-0">Total Tenants</p>
                <p class="text-h5 font-weight-bold mb-0">{{ superStats.total }}</p>
              </div>
            </v-card-text>
          </v-card>
        </v-col>
        <v-col cols="12" sm="6" lg="3">
          <v-card rounded="xl" color="green" variant="tonal">
            <v-card-text class="d-flex align-center ga-4 pa-5">
              <v-icon color="green" size="36">mdi-check-circle</v-icon>
              <div>
                <p class="text-body-2 text-medium-emphasis mb-0">Active</p>
                <p class="text-h5 font-weight-bold mb-0">{{ superStats.active }}</p>
              </div>
            </v-card-text>
          </v-card>
        </v-col>
        <v-col cols="12" sm="6" lg="3">
          <v-card rounded="xl" color="red" variant="tonal">
            <v-card-text class="d-flex align-center ga-4 pa-5">
              <v-icon color="red" size="36">mdi-close-circle</v-icon>
              <div>
                <p class="text-body-2 text-medium-emphasis mb-0">Inactive</p>
                <p class="text-h5 font-weight-bold mb-0">{{ superStats.inactive }}</p>
              </div>
            </v-card-text>
          </v-card>
        </v-col>
        <v-col cols="12" sm="6" lg="3">
          <v-card rounded="xl" color="purple" variant="tonal">
            <v-card-text class="d-flex align-center ga-4 pa-5">
              <v-icon color="purple" size="36">mdi-account-group</v-icon>
              <div>
                <p class="text-body-2 text-medium-emphasis mb-0">Total Admins</p>
                <p class="text-h5 font-weight-bold mb-0">{{ superStats.admins }}</p>
              </div>
            </v-card-text>
          </v-card>
        </v-col>
      </v-row>

      <!-- Quick Actions -->
      <v-row class="mb-6">
        <v-col cols="12">
          <h2 class="text-h6 font-weight-semibold mb-3">Quick Actions</h2>
        </v-col>
        <v-col cols="12" sm="6" md="4">
          <v-card rounded="xl" hover class="cursor-pointer" @click="router.push('/admin/tenants')">
            <v-card-text class="d-flex align-center ga-4 pa-5">
              <v-avatar color="blue" variant="tonal" size="44">
                <v-icon>mdi-office-building-plus</v-icon>
              </v-avatar>
              <div>
                <p class="font-weight-semibold mb-0">Add New Tenant</p>
                <p class="text-body-2 text-medium-emphasis mb-0">Onboard a matrimonial centre</p>
              </div>
              <v-spacer />
              <v-icon color="medium-emphasis">mdi-chevron-right</v-icon>
            </v-card-text>
          </v-card>
        </v-col>
        <v-col cols="12" sm="6" md="4">
          <v-card rounded="xl" hover class="cursor-pointer" @click="router.push('/admin/tenants')">
            <v-card-text class="d-flex align-center ga-4 pa-5">
              <v-avatar color="purple" variant="tonal" size="44">
                <v-icon>mdi-office-building-cog</v-icon>
              </v-avatar>
              <div>
                <p class="font-weight-semibold mb-0">Manage Tenants</p>
                <p class="text-body-2 text-medium-emphasis mb-0">View and edit all centres</p>
              </div>
              <v-spacer />
              <v-icon color="medium-emphasis">mdi-chevron-right</v-icon>
            </v-card-text>
          </v-card>
        </v-col>
      </v-row>

      <!-- Tenant List -->
      <v-row>
        <v-col cols="12">
          <v-card rounded="xl">
            <v-card-title class="pa-5 pb-0 d-flex align-center">
              <span>Registered Tenants</span>
              <v-spacer />
              <v-btn
                variant="tonal"
                color="primary"
                size="small"
                prepend-icon="mdi-reload"
                :loading="loadingTenants"
                @click="loadTenants"
              >
                Refresh
              </v-btn>
            </v-card-title>
            <v-card-text class="pa-0">
              <v-data-table
                :headers="tenantHeaders"
                :items="tenants"
                :loading="loadingTenants"
                items-per-page="10"
                class="rounded-xl"
              >
                <template #item.is_active="{ item }">
                  <v-chip :color="item.is_active ? 'success' : 'error'" size="small">
                    {{ item.is_active ? 'Active' : 'Inactive' }}
                  </v-chip>
                </template>
                <template #item.plan="{ item }">
                  <v-chip color="blue" size="small" variant="tonal">{{ item.plan }}</v-chip>
                </template>
                <template #item.max_users="{ item }">
                  {{ item.max_users }} users / {{ item.max_admins }} admins
                </template>
              </v-data-table>
            </v-card-text>
          </v-card>
        </v-col>
      </v-row>
    </template>
  </div>
</template>

<script lang="ts" setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import client from '@/api/client'

const router = useRouter()
const auth = useAuthStore()

// ────────────────────────────────────────────────────────────────────────────
// SUPER ADMIN state
// ────────────────────────────────────────────────────────────────────────────
const tenants = ref<any[]>([])
const loadingTenants = ref(false)

const superStats = computed(() => ({
  total: tenants.value.length,
  active: tenants.value.filter((t) => t.is_active).length,
  inactive: tenants.value.filter((t) => !t.is_active).length,
  admins: tenants.value.reduce((sum, t) => sum + (t.max_admins ?? 0), 0),
}))

const tenantHeaders = [
  { title: 'Name', key: 'name', sortable: true },
  { title: 'Slug', key: 'slug' },
  { title: 'Contact Email', key: 'contact_email' },
  { title: 'Plan', key: 'plan' },
  { title: 'Capacity', key: 'max_users', sortable: false },
  { title: 'Status', key: 'is_active', sortable: true },
]

async function loadTenants() {
  loadingTenants.value = true
  try {
    const res = await client.get('/admin/tenants/', { params: { page: 1, size: 100 } }).then((r) => r.data)
    tenants.value = res.items ?? res
  } catch {
    tenants.value = []
  } finally {
    loadingTenants.value = false
  }
}

onMounted(() => {
  if (auth.isSuperAdmin) void loadTenants()
})
</script>
