<template>
  <div>
    <div class="d-flex align-center ga-3 mb-6">
      <div>
        <h1 class="text-h5 font-weight-bold mb-0">My Profile</h1>
        <p class="text-body-2 text-medium-emphasis mb-0">Keep your profile complete to get better matches</p>
      </div>
      <v-spacer />
      <v-chip
        v-if="profileData"
        :color="profileData.status === 'active' ? 'success' : 'warning'"
        size="small" variant="tonal"
      >
        <v-icon start size="14">mdi-circle-small</v-icon>
        {{ profileData.status ?? 'draft' }}
      </v-chip>
    </div>

    <ApprovalNotice
      v-if="profileData"
      :profile="profileData"
      @asked="qc.invalidateQueries({ queryKey: ['my-profile'] })"
    />

    <!-- Caste-lock warning banner -->
    <v-alert
      v-if="casteLocked && !form.caste && !isPending"
      type="warning"
      variant="tonal"
      class="mb-4"
      prominent
    >
      <template #prepend>
        <v-icon size="28">mdi-lock-alert</v-icon>
      </template>
      Your centre requires a caste to be set. Please select your caste under
      <strong>Personal Details</strong> to be visible in profile listings.
    </v-alert>

    <div v-if="isPending" class="d-flex justify-center py-12">
      <v-progress-circular indeterminate color="primary" size="48" />
    </div>

    <div v-else>
      <!-- -- Profile header (full width) --------------------------------- -->
      <v-card rounded="xl" class="pa-5 mb-4" elevation="2">
        <div class="d-flex flex-column flex-sm-row align-center ga-5">
          <!-- Completion ring wraps the avatar -->
          <div class="sidebar-avatar-wrap flex-shrink-0">
            <v-progress-circular
              :model-value="profileCompletion"
              :size="102" :width="3"
              color="primary"
              class="sidebar-progress"
            />
            <v-tooltip text="Change profile picture" location="bottom">
              <template #activator="{ props: tp }">
                <v-avatar
                  v-bind="tp"
                  size="96"
                  class="cursor-pointer sidebar-avatar"
                  color="primary"
                  style="overflow:hidden"
                  @click="avatarInput?.click()"
                >
                  <v-img v-if="memberAvatarUrl" :src="memberAvatarUrl" cover />
                  <v-icon v-else size="52" color="white">mdi-account</v-icon>
                </v-avatar>
              </template>
            </v-tooltip>
          </div>
          <input
            ref="avatarInput"
            type="file"
            accept="image/jpeg,image/png,image/webp"
            style="display:none"
            @change="uploadMemberAvatar"
          />

          <!-- Identity + completion -->
          <div class="flex-grow-1 text-center text-sm-left">
            <div class="d-flex flex-column flex-sm-row align-center ga-2 mb-1">
              <span class="text-h6 font-weight-bold">{{ fullName || 'Your Name' }}</span>
              <v-chip
                :color="profileData?.status === 'active' ? 'success' : 'warning'"
                size="small"
              >
                {{ profileData?.status ?? 'draft' }}
              </v-chip>
            </div>
            <div v-if="uploadingMemberAvatar" class="text-caption text-medium-emphasis mb-1">
              <v-progress-circular indeterminate size="12" width="2" color="primary" class="mr-1" />
              Uploading...
            </div>
            <div class="text-caption mb-2" :class="profileCompletion === 100 ? 'text-success' : 'text-primary'">
              <v-icon size="13">{{ profileCompletion === 100 ? 'mdi-check-circle' : 'mdi-progress-check' }}</v-icon>
              {{ profileCompletion }}% profile complete
            </div>
            <v-progress-linear
              :model-value="profileCompletion"
              :color="profileCompletion === 100 ? 'success' : 'primary'"
              height="6"
              rounded
              class="mb-2 mx-auto mx-sm-0"
              style="max-width:420px"
            />
            <div class="text-caption text-medium-emphasis">
              <v-icon size="12" color="warning">mdi-lock</v-icon> = visible only to you by default
            </div>
          </div>
        </div>
      </v-card>

      <!-- -- Sections (full width) --------------------------------------- -->
      <v-expansion-panels v-model="openPanels" multiple variant="accordion">

          <!-- 1. Personal Details -->
          <v-expansion-panel rounded="xl" class="mb-2">
            <v-expansion-panel-title>
              <v-icon class="mr-2" color="primary">mdi-account-circle</v-icon>
              <span class="font-weight-semibold">Personal Details</span>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-1">
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="fullName"
                    label="Full Name"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-account"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-select
                    v-model="form.gender"
                    label="Gender"
                    :items="genderOptions"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-gender-male-female"
                    :readonly="!!profileData?.gender"
                    :hint="profileData?.gender ? 'Set during registration � cannot be changed' : ''"
                    :persistent-hint="!!profileData?.gender"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <div class="text-caption text-medium-emphasis mb-1">
                    Height: {{ form.height_cm ?? 165 }} cm
                  </div>
                  <v-slider
                    :model-value="form.height_cm ?? undefined"
                    @update:model-value="form.height_cm = $event"
                    :min="60"
                    :max="200"
                    :step="1"
                    color="primary"
                    thumb-label
                    label="Height (cm)"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <div class="text-caption text-medium-emphasis mb-1">
                    Weight: {{ form.weight_kg ?? 60 }} kg
                  </div>
                  <v-slider
                    :model-value="form.weight_kg ?? undefined"
                    @update:model-value="form.weight_kg = $event"
                    :min="35"
                    :max="120"
                    :step="1"
                    color="primary"
                    thumb-label
                    label="Weight (kg)"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-select
                    v-model="form.marital_status"
                    label="Marital Status"
                    :items="maritalOptions"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-ring"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-select
                    v-model="form.mother_tongue"
                    label="Mother Tongue"
                    :items="motherTongueOptions"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-translate"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-select
                    v-model="form.religion"
                    label="Religion"
                    :items="religionOptions"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-temple-hindu"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-select
                    v-model="form.caste"
                    label="Caste"
                    :items="tenantCastes"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-account-group"
                    :clearable="!(casteLocked && !!profileData?.caste)"
                    :loading="loadingCastes"
                    :no-data-text="loadingCastes ? 'Loading…' : 'No castes configured by your centre'"
                    :readonly="casteLocked && !!profileData?.caste"
                    :hint="casteLocked && !!profileData?.caste ? 'Caste is locked by your centre and cannot be changed' : ''"
                    :persistent-hint="casteLocked && !!profileData?.caste"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="form.sub_caste"
                    label="Sub-Caste"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-account-group-outline"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-select
                    v-model="form.complexion"
                    label="Complexion"
                    :items="complexionOptions"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-palette"
                    clearable
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-select
                    v-model="form.blood_group"
                    label="Blood Group"
                    :items="bloodGroupOptions"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-water"
                    clearable
                  />
                </v-col>
                <v-col cols="12">
                  <v-text-field
                    v-model="form.disabilities"
                    label="Disabilities"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-wheelchair-accessibility"
                    placeholder="None or describe if any"
                  />
                </v-col>
              </v-row>
              <v-btn
                color="primary"
                :loading="sec.personal"
                prepend-icon="mdi-content-save"
                class="mt-2"
                @click="savePersonal"
              >
                Save Personal Details
              </v-btn>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- 2. Family Details -->
          <v-expansion-panel rounded="xl" class="mb-2">
            <v-expansion-panel-title>
              <v-icon class="mr-2" color="orange-darken-2">mdi-home-heart</v-icon>
              <span class="font-weight-semibold">Family Details</span>
              <v-spacer />
              <v-icon size="16" :color="form.family_visible ? 'success' : 'warning'" class="mr-2">
                {{ form.family_visible ? 'mdi-lock-open-variant' : 'mdi-lock' }}
              </v-icon>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-1">
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="form.father_name"
                    label="Father's Name"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-account-tie"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="form.father_occupation"
                    label="Father's Occupation"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-briefcase-outline"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="form.mother_name"
                    label="Mother's Name"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-account-heart"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="form.mother_occupation"
                    label="Mother's Occupation"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-briefcase-outline"
                  />
                </v-col>
                <v-col cols="12">
                  <v-textarea
                    v-model="form.siblings_details"
                    label="Siblings Details (e.g. 2 brothers, 1 sister married)"
                    rows="2"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-account-multiple"
                  />
                </v-col>
              </v-row>
              <v-btn
                color="orange-darken-2"
                :loading="sec.family"
                prepend-icon="mdi-content-save"
                class="mt-2"
                @click="saveFamily"
              >
                Save Family Details
              </v-btn>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- 3. Birth Details -->
          <v-expansion-panel rounded="xl" class="mb-2">
            <v-expansion-panel-title>
              <v-icon class="mr-2" color="indigo">mdi-calendar-star</v-icon>
              <span class="font-weight-semibold">Birth Details</span>
              <v-spacer />
              <v-icon size="16" :color="form.birth_visible ? 'success' : 'warning'" class="mr-2">
                {{ form.birth_visible ? 'mdi-lock-open-variant' : 'mdi-lock' }}
              </v-icon>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-1">
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="form.date_of_birth"
                    label="Date of Birth"
                    type="date"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-calendar"
                    :max="maxDob"
                    :rules="[dobRule]"
                    hint="Must be at least 18 years old"
                    persistent-hint
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="form.time_of_birth"
                    label="Time of Birth"
                    type="time"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-clock-outline"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-autocomplete
                    v-model="form.birth_place"
                    :items="birthPlaceItems"
                    :loading="birthPlaceLoading"
                    label="Birth Place"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-map-marker"
                    no-filter
                    clearable
                    hide-no-data
                    @update:search="onBirthPlaceInput"
                    @update:modelValue="onBirthPlaceSelected"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-select
                    v-model="form.rashi"
                    label="Rasi (Zodiac Sign)"
                    :items="rashiOptions"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-zodiac-aries"
                    clearable
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-select
                    v-model="form.star"
                    label="Star (Nakshatra)"
                    :items="starOptions"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-star-four-points"
                    clearable
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-select
                    v-model="form.dhosam"
                    label="Dhosam"
                    :items="dhosamOptions"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-alert-circle-outline"
                    clearable
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-select
                    v-model="horoscopeAction"
                    label="Horoscope"
                    :items="horoscopeActionItems"
                    item-title="title"
                    item-value="value"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-file-document-outline"
                    :hint="form.horoscope_key ? 'Horoscope already uploaded' : 'Choose how to add your horoscope'"
                    persistent-hint
                    clearable
                  />
                </v-col>
                <v-col cols="12" sm="6" class="d-flex align-start">
                  <v-btn
                    v-if="form.horoscope_key && horoscopeUrl"
                    :href="horoscopeUrl"
                    target="_blank"
                    color="indigo"
                    variant="outlined"
                    prepend-icon="mdi-eye-outline"
                    size="large"
                  >
                    View Uploaded Horoscope
                  </v-btn>
                </v-col>
                <!-- Hidden file input for horoscope upload -->
                <input
                  ref="horoscopeInput"
                  type="file"
                  accept=".pdf,image/*"
                  style="display:none"
                  @change="onHoroscopeFileChosen"
                />
              </v-row>
              <v-btn
                color="indigo"
                :loading="sec.birth"
                prepend-icon="mdi-content-save"
                class="mt-2"
                @click="saveBirth"
              >
                Save Birth Details
              </v-btn>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- 4. Professional Details -->
          <v-expansion-panel rounded="xl" class="mb-2">
            <v-expansion-panel-title>
              <v-icon class="mr-2" color="teal">mdi-briefcase</v-icon>
              <span class="font-weight-semibold">Professional Details</span>
              <v-spacer />
              <v-icon size="16" :color="form.professional_visible ? 'success' : 'warning'" class="mr-2">
                {{ form.professional_visible ? 'mdi-lock-open-variant' : 'mdi-lock' }}
              </v-icon>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-1">
                <v-col cols="12" sm="6">
                  <v-select
                    v-model="form.qualification"
                    label="Qualification"
                    :items="qualificationOptions"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-school"
                    clearable
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="form.profession"
                    label="Profession"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-account-hard-hat"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="form.working_at"
                    label="Working At (Employer / Organisation)"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-office-building"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-select
                    v-model="form.income_range"
                    label="Income Range"
                    :items="incomeOptions"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-currency-inr"
                    clearable
                  />
                </v-col>
              </v-row>
              <v-btn
                color="teal"
                :loading="sec.professional"
                prepend-icon="mdi-content-save"
                class="mt-2"
                @click="saveProfessional"
              >
                Save Professional Details
              </v-btn>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- 5. Contact Details -->
          <v-expansion-panel rounded="xl" class="mb-2">
            <v-expansion-panel-title>
              <v-icon class="mr-2" color="blue-darken-2">mdi-phone</v-icon>
              <span class="font-weight-semibold">Contact Details</span>
              <v-spacer />
              <v-icon size="16" :color="form.contact_visible ? 'success' : 'warning'" class="mr-2">
                {{ form.contact_visible ? 'mdi-lock-open-variant' : 'mdi-lock' }}
              </v-icon>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-1">
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="form.mobile"
                    label="Mobile Number"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-cellphone"
                    :readonly="!!authUser?.phone"
                    :hint="authUser?.phone ? 'Set during registration � cannot be changed' : '10-digit (7558112327) or with code (+917558112327)'"
                    persistent-hint
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="form.whatsapp"
                    label="WhatsApp Number"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-whatsapp"
                    hint="10-digit (7558112327) or with code (+917558112327)"
                    persistent-hint
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="form.native_place"
                    label="Native Place"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-map-marker-outline"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="form.current_location"
                    label="Current Location"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-map-marker"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="form.city"
                    label="City"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-city"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="form.state"
                    label="State"
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-map"
                  />
                </v-col>
              </v-row>
              <v-btn
                color="blue-darken-2"
                :loading="sec.contact"
                prepend-icon="mdi-content-save"
                class="mt-2"
                @click="saveContact"
              >
                Save Contact Details
              </v-btn>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- 6. Photos -->
          <v-expansion-panel rounded="xl" class="mb-2">
            <v-expansion-panel-title>
              <v-icon class="mr-2" color="pink-darken-2">mdi-image-multiple</v-icon>
              <span class="font-weight-semibold">Photos</span>
              <v-chip size="x-small" class="ml-2" color="grey">
                {{ (form.photo_keys || []).length }} / 10
              </v-chip>
              <v-spacer />
              <v-icon size="16" :color="form.photo_visible ? 'success' : 'warning'" class="mr-2">
                {{ form.photo_visible ? 'mdi-lock-open-variant' : 'mdi-lock' }}
              </v-icon>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <div class="d-flex flex-wrap ga-3 mb-4">
                <v-card
                  v-for="(key, i) in (form.photo_keys || [])"
                  :key="key"
                  width="96"
                  height="96"
                  rounded="lg"
                  class="d-flex flex-column align-center justify-center position-relative"
                  color="grey-lighten-3"
                  elevation="1"
                  style="overflow:hidden"
                >
                  <!-- Actual photo thumbnail -->
                  <v-img
                    v-if="photoUrls[key]"
                    :src="photoUrls[key]"
                    width="96"
                    height="96"
                    cover
                  >
                    <template #error>
                      <div class="d-flex flex-column align-center justify-center fill-height">
                        <v-icon color="grey-darken-1" size="28">mdi-image-broken</v-icon>
                      </div>
                    </template>
                  </v-img>
                  <div v-else class="d-flex flex-column align-center justify-center fill-height">
                    <v-progress-circular indeterminate size="20" color="primary" />
                  </div>
                  <!-- Photo number badge -->
                  <v-chip
                    size="x-small"
                    class="position-absolute"
                    style="bottom:2px; left:2px; opacity:0.85"
                    color="black"
                    variant="flat"
                  >
                    {{ i + 1 }}
                  </v-chip>
                  <!-- Delete button -->
                  <v-btn
                    icon
                    size="x-small"
                    color="error"
                    class="position-absolute"
                    style="top:2px; right:2px; opacity:0.85"
                    :loading="deletingPhoto === key"
                    @click.stop="removePhoto(key)"
                  >
                    <v-icon size="14">mdi-close</v-icon>
                  </v-btn>
                </v-card>
                <v-card
                  v-if="(form.photo_keys || []).length < 10"
                  width="96"
                  height="96"
                  rounded="lg"
                  class="d-flex align-center justify-center cursor-pointer hover-border"
                  color="grey-lighten-5"
                  border
                  elevation="0"
                  @click="photoInput?.click()"
                >
                  <v-icon color="primary" size="32">mdi-plus-circle-outline</v-icon>
                </v-card>
              </div>
              <input ref="photoInput" type="file" accept="image/*" multiple style="display:none" @change="uploadPhotos" />
              <p class="text-caption text-medium-emphasis">
                Upload up to 10 photos. Supported formats: JPG, PNG, WebP.
                Requires cloud storage (S3) to be configured.
              </p>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- 7. Privacy Controls -->
          <v-expansion-panel rounded="xl" class="mb-2">
            <v-expansion-panel-title>
              <v-icon class="mr-2" color="deep-purple">mdi-shield-lock</v-icon>
              <span class="font-weight-semibold">Privacy Controls</span>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-alert type="info" variant="tonal" density="compact" class="mb-4">
                Personal details are always visible. Toggle sections below to control what others can see.
              </v-alert>
              <v-list lines="two" class="pa-0">
                <v-list-item
                  title="Photos"
                  subtitle="Allow other members to see your photos"
                  rounded="lg"
                  class="mb-1"
                >
                  <template #append>
                    <v-switch v-model="form.photo_visible" color="primary" hide-details inset />
                  </template>
                </v-list-item>
                <v-divider />
                <v-list-item
                  title="Birth Details"
                  subtitle="Rasi, Star, Dhosam and horoscope document"
                  rounded="lg"
                  class="mb-1"
                >
                  <template #append>
                    <v-switch v-model="form.birth_visible" color="primary" hide-details inset />
                  </template>
                </v-list-item>
                <v-divider />
                <v-list-item
                  title="Professional Details"
                  subtitle="Qualification, employer and income range"
                  rounded="lg"
                  class="mb-1"
                >
                  <template #append>
                    <v-switch v-model="form.professional_visible" color="primary" hide-details inset />
                  </template>
                </v-list-item>
                <v-divider />
                <v-list-item
                  title="Family Details"
                  subtitle="Parents names, occupations, siblings"
                  rounded="lg"
                  class="mb-1"
                >
                  <template #append>
                    <v-switch v-model="form.family_visible" color="primary" hide-details inset />
                  </template>
                </v-list-item>
                <v-divider />
                <v-list-item
                  title="Contact Details"
                  subtitle="Mobile, WhatsApp and location"
                  rounded="lg"
                  class="mb-1"
                >
                  <template #append>
                    <v-switch v-model="form.contact_visible" color="primary" hide-details inset />
                  </template>
                </v-list-item>
                <v-divider />
                <v-list-item
                  title="Horoscope Document"
                  subtitle="PDF or image of your horoscope chart"
                  rounded="lg"
                >
                  <template #append>
                    <v-switch v-model="form.horoscope_visible" color="primary" hide-details inset />
                  </template>
                </v-list-item>
              </v-list>
              <v-btn
                color="deep-purple"
                :loading="sec.privacy"
                prepend-icon="mdi-content-save"
                class="mt-4"
                @click="savePrivacy"
              >
                Save Privacy Settings
              </v-btn>
            </v-expansion-panel-text>
          </v-expansion-panel>

          <!-- 8. Partner Preferences -->
          <v-expansion-panel rounded="xl" class="mb-2">
            <v-expansion-panel-title>
              <v-icon class="mr-2" color="red-darken-2">mdi-heart-search</v-icon>
              <span class="font-weight-semibold">Partner Preferences</span>
            </v-expansion-panel-title>
            <v-expansion-panel-text>
              <v-row class="mt-1">
                <!-- Age Range -->
                <v-col cols="12" sm="6">
                  <div class="text-caption text-medium-emphasis mb-1">
                    Age Range: {{ ageRange[0] }} � {{ ageRange[1] }} years
                  </div>
                  <v-range-slider
                    v-model="ageRange"
                    :min="18"
                    :max="80"
                    :step="1"
                    color="primary"
                    strict
                    hide-details
                  />
                </v-col>
                <!-- Height Range -->
                <v-col cols="12" sm="6">
                  <div class="text-caption text-medium-emphasis mb-1">
                    Height Range: {{ heightRange[0] }} � {{ heightRange[1] }} cm
                  </div>
                  <v-range-slider
                    v-model="heightRange"
                    :min="60"
                    :max="200"
                    :step="1"
                    color="primary"
                    strict
                    hide-details
                  />
                </v-col>
                <!-- Weight Range -->
                <v-col cols="12" sm="6">
                  <div class="text-caption text-medium-emphasis mb-1">
                    Weight Range: {{ weightRange[0] }} � {{ weightRange[1] }} kg
                  </div>
                  <v-range-slider
                    v-model="weightRange"
                    :min="35"
                    :max="120"
                    :step="1"
                    color="primary"
                    strict
                    hide-details
                  />
                </v-col>
                <!-- Qualification -->
                <v-col cols="12" sm="6">
                  <v-select
                    v-model="prefForm.qualifications"
                    label="Qualification"
                    :items="qualificationOptions"
                    multiple
                    chips
                    closable-chips
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-school"
                  />
                </v-col>
                <!-- Income Range -->
                <v-col cols="12" sm="6">
                  <v-select
                    v-model="prefForm.income_ranges"
                    label="Income Range"
                    :items="incomeOptions"
                    multiple
                    chips
                    closable-chips
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-currency-inr"
                  />
                </v-col>
                <!-- Current Locations -->
                <v-col cols="12" sm="6">
                  <v-combobox
                    v-model="prefForm.current_locations"
                    label="Current Location(s)"
                    multiple
                    chips
                    closable-chips
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-map-marker"
                    hint="Type a city/district and press Enter"
                    persistent-hint
                  />
                </v-col>
                <!-- Native Locations -->
                <v-col cols="12" sm="6">
                  <v-combobox
                    v-model="prefForm.native_locations"
                    label="Native Location(s)"
                    multiple
                    chips
                    closable-chips
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-map-marker-outline"
                    hint="Type a place and press Enter"
                    persistent-hint
                  />
                </v-col>
                <!-- Dhosam -->
                <v-col cols="12" sm="6">
                  <v-select
                    v-model="prefForm.dhosam"
                    label="Dhosam (acceptable)"
                    :items="dhosamOptions"
                    multiple
                    chips
                    closable-chips
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-alert-circle-outline"
                  />
                </v-col>
                <!-- Rasi -->
                <v-col cols="12" sm="6">
                  <v-select
                    v-model="prefForm.rashi"
                    label="Rasi (preferred)"
                    :items="rashiOptions"
                    multiple
                    chips
                    closable-chips
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-zodiac-aries"
                  />
                </v-col>
                <!-- Castes -->
                <v-col cols="12" sm="6">
                  <v-select
                    v-model="prefForm.castes"
                    label="Caste (preferred)"
                    :items="tenantCastes"
                    multiple
                    chips
                    closable-chips
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-account-group"
                    :loading="loadingCastes"
                    :no-data-text="loadingCastes ? 'Loading…' : 'No castes configured by your centre'"
                  />
                </v-col>
                <!-- Star -->
                <v-col cols="12">
                  <v-select
                    v-model="prefForm.star"
                    label="Star / Nakshatra (preferred)"
                    :items="starOptions"
                    multiple
                    chips
                    closable-chips
                    variant="outlined"
                    density="compact"
                    prepend-inner-icon="mdi-star-four-points"
                  />
                </v-col>
              </v-row>
              <v-btn
                color="red-darken-2"
                :loading="sec.prefs"
                prepend-icon="mdi-content-save"
                class="mt-2"
                @click="savePreferences"
              >
                Save Partner Preferences
              </v-btn>
            </v-expansion-panel-text>
          </v-expansion-panel>

      </v-expansion-panels>
    </div>

    <!-- Success / Error Snackbar -->
    <v-snackbar v-model="snack.show" :color="snack.color" timeout="3000" location="bottom right">
      {{ snack.message }}
    </v-snackbar>

    <!-- Horoscope Generation Confirmation Dialog -->
    <v-dialog v-model="horoscopeConfirmDialog" max-width="520" persistent>
      <v-card rounded="xl">
        <v-card-title class="d-flex align-center pa-4">
          <v-icon color="deep-purple" class="mr-2">mdi-creation</v-icon>
          Confirm Horoscope Details
        </v-card-title>
        <v-divider />
        <v-card-text class="pa-4">
          <p class="text-body-2 text-medium-emphasis mb-3">
            Please verify the details below before generating. Missing fields are highlighted.
          </p>
          <v-table density="compact">
            <tbody>
              <tr>
                <td class="font-weight-medium" style="width:40%">Full Name</td>
                <td :class="fullName ? '' : 'text-error font-weight-bold'">
                  {{ fullName || '? Missing � fill Personal Details' }}
                </td>
              </tr>
              <tr>
                <td class="font-weight-medium">Father's Name</td>
                <td :class="form.father_name ? '' : 'text-warning'">
                  {{ form.father_name || '(empty � optional)' }}
                </td>
              </tr>
              <tr>
                <td class="font-weight-medium">Mother's Name</td>
                <td :class="form.mother_name ? '' : 'text-warning'">
                  {{ form.mother_name || '(empty � optional)' }}
                </td>
              </tr>
              <tr>
                <td class="font-weight-medium">Date of Birth</td>
                <td :class="form.date_of_birth ? '' : 'text-error font-weight-bold'">
                  {{ form.date_of_birth || '? Missing � required' }}
                </td>
              </tr>
              <tr>
                <td class="font-weight-medium">Time of Birth</td>
                <td :class="form.time_of_birth ? '' : 'text-error font-weight-bold'">
                  {{ form.time_of_birth || '? Missing � required' }}
                </td>
              </tr>
              <tr>
                <td class="font-weight-medium">Birth Place</td>
                <td :class="form.birth_place ? '' : 'text-error font-weight-bold'">
                  {{ form.birth_place || '? Missing � required' }}
                </td>
              </tr>
              <tr>
                <td class="font-weight-medium">Coordinates</td>
                <td :class="birthPlaceCoords ? '' : 'text-error font-weight-bold'">
                  <template v-if="birthPlaceCoords">
                    {{ birthPlaceCoords.lat.toFixed(4) }}�, {{ birthPlaceCoords.lng.toFixed(4) }}�
                  </template>
                  <template v-else>
                    ? Select birth place from dropdown
                  </template>
                </td>
              </tr>
            </tbody>
          </v-table>
        </v-card-text>
        <v-divider />
        <v-card-actions class="pa-4">
          <v-btn variant="text" @click="horoscopeConfirmDialog = false; horoscopeAction = null">Cancel</v-btn>
          <v-spacer />
          <v-btn
            color="deep-purple"
            variant="elevated"
            :disabled="!canGenerateHoroscope"
            :loading="generatingHoroscope"
            prepend-icon="mdi-creation"
            @click="generateHoroscope"
          >
            Confirm &amp; Generate
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>

<script lang="ts" setup>
import { ref, computed, watch, nextTick, onMounted, reactive } from 'vue'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { profilesApi, preferencesApi, usersApi, filesApi } from '@/api/profiles'
import { castesApi } from '@/api/castes'
import { useAuthStore } from '@/stores/auth'
import ApprovalNotice from '@/components/profiles/ApprovalNotice.vue'
import type { Profile, PartnerPreference } from '@/types'

const authStore = useAuthStore()
const authUser = computed(() => authStore.user)
const qc = useQueryClient()

// -- Profile query ------------------------------------------------------------
// Scope the query key by user ID so two different users logged in
// sequentially never share each other's cached profile data.
const { data: profileData, isPending } = useQuery({
  queryKey: ['my-profile', authStore.user?.id],
  queryFn: () => profilesApi.mine(),
  retry: false,
  staleTime: 60_000,   // keep cache fresh for 60 s to survive navigation
})

// -- State --------------------------------------------------------------------
const fullName = ref('')
const openPanels = ref([0])

const profileCompletion = computed(() => {
  const checks = [
    !!fullName.value,
    !!form.value.gender,
    !!form.value.date_of_birth,
    !!form.value.religion,
    !!form.value.caste,
    !!form.value.qualification,
    !!form.value.profession,
    !!form.value.mobile,
    !!form.value.city,
    !!memberAvatarUrl.value,
  ]
  return Math.round((checks.filter(Boolean).length / checks.length) * 100)
})
const avatarInput = ref<HTMLInputElement | null>(null)
const photoInput = ref<HTMLInputElement | null>(null)
const horoscopeFile = ref<File | null>(null)
const horoscopeInput = ref<HTMLInputElement | null>(null)
const horoscopeUrl = ref<string | null>(null)
const generatingHoroscope = ref(false)
const horoscopeConfirmDialog = ref(false)
const horoscopeAction = ref<'upload' | 'generate' | null>(null)

// -- Tenant caste list (for dropdowns) ----------------------------------------
const tenantCastes = ref<string[]>([])
const loadingCastes = ref(false)
const casteLocked = ref(false)

async function loadTenantCastes() {
  loadingCastes.value = true
  try {
    tenantCastes.value = await castesApi.list()
    const lockStatus = await castesApi.getLockStatus()
    casteLocked.value = lockStatus.caste_locked
  } catch {
    // Not configured yet – leave empty
  } finally {
    loadingCastes.value = false
  }
}

const horoscopeActionItems = [
  { title: 'Upload Horoscope', value: 'upload' },
  { title: 'Generate Horoscope Online', value: 'generate' },
]

watch(horoscopeAction, (val) => {
  if (val === 'upload') {
    nextTick(() => horoscopeInput.value?.click())
  } else if (val === 'generate') {
    horoscopeConfirmDialog.value = true
  }
})

function onHoroscopeFileChosen(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0] ?? null
  if (!file) { horoscopeAction.value = null; return }
  horoscopeFile.value = file
  uploadHoroscope()
  horoscopeAction.value = null
  // reset so same file can be chosen again
  if (horoscopeInput.value) horoscopeInput.value.value = ''
}

// -- Birth Place autocomplete (Nominatim) -------------------------------------
interface NominatimPlace { display_name: string; lat: string; lon: string }
const birthPlaceSearch = ref('')
const birthPlaceItems = ref<string[]>([])
const birthPlaceLoading = ref(false)
const birthPlaceCoords = ref<{ lat: number; lng: number } | null>(null)
let birthPlaceTimer: ReturnType<typeof setTimeout> | null = null

function onBirthPlaceInput(val: string) {
  if (birthPlaceTimer) clearTimeout(birthPlaceTimer)
  if (!val || val.length < 3) { birthPlaceItems.value = []; return }
  birthPlaceTimer = setTimeout(() => searchBirthPlaces(val), 400)
}

async function searchBirthPlaces(q: string) {
  birthPlaceLoading.value = true
  try {
    const res = await fetch(
      'https://nominatim.openstreetmap.org/search?' +
      new URLSearchParams({ q, format: 'json', limit: '5', addressdetails: '1' }),
      { headers: { Accept: 'application/json' } },
    )
    if (!res.ok) return
    const data: NominatimPlace[] = await res.json()
    nominatimCache.length = 0
    nominatimCache.push(...data)
    birthPlaceItems.value = data.map((d) => d.display_name)
  } catch { /* network error � ignore */ } finally {
    birthPlaceLoading.value = false
  }
}

const nominatimCache: NominatimPlace[] = []

function onBirthPlaceSelected(val: string | null) {
  if (!val) { birthPlaceCoords.value = null; return }
  const match = nominatimCache.find((d) => d.display_name === val)
  if (match) {
    birthPlaceCoords.value = { lat: parseFloat(match.lat), lng: parseFloat(match.lon) }
  }
}

/** Geocode a place string via Nominatim and store the coords. */
async function geocodeBirthPlace(place: string) {
  try {
    const res = await fetch(
      'https://nominatim.openstreetmap.org/search?' +
      new URLSearchParams({ q: place, format: 'json', limit: '1' }),
      { headers: { Accept: 'application/json' } },
    )
    if (!res.ok) return
    const data: NominatimPlace[] = await res.json()
    if (data.length) {
      birthPlaceCoords.value = { lat: parseFloat(data[0].lat), lng: parseFloat(data[0].lon) }
    }
  } catch { /* network error � ignore */ }
}
const sec = ref({ personal: false, birth: false, professional: false, family: false, contact: false, privacy: false, prefs: false })
const snack = ref({ show: false, color: 'success', message: '' })

// -- Avatar state -------------------------------------------------------------
const memberAvatarUrl = ref<string | null>(null)
const uploadingMemberAvatar = ref(false)

// -- Photo thumbnail URLs ------------------------------------------------------
// Map from S3 object_key ? presigned GET URL for display
const photoUrls = reactive<Record<string, string>>({})

// -- Photo deletion state ------------------------------------------------------
const deletingPhoto = ref<string | null>(null)

// -- Profile form -------------------------------------------------------------
const form = ref<Partial<Profile>>({
  gender: null,
  height_cm: 165,
  weight_kg: 60,
  complexion: null,
  blood_group: null,
  disabilities: '',
  marital_status: 'never_married',
  mother_tongue: null,
  religion: null,
  caste: '',
  sub_caste: '',
  date_of_birth: null,
  time_of_birth: null,
  birth_place: '',
  rashi: null,
  star: null,
  dhosam: null,
  horoscope_key: null,
  qualification: null,
  profession: '',
  working_at: '',
  income_range: null,
  father_name: '',
  father_occupation: '',
  mother_name: '',
  mother_occupation: '',
  siblings_details: '',
  mobile: '',
  whatsapp: '',
  native_place: '',
  current_location: '',
  city: '',
  state: '',
  photo_keys: [],
  personal_visible: true,
  photo_visible: false,
  birth_visible: false,
  professional_visible: false,
  family_visible: false,
  contact_visible: false,
  horoscope_visible: false,
})

// -- Partner preferences form --------------------------------------------------
const prefForm = ref<Partial<PartnerPreference>>({
  age_min: 22,
  age_max: 35,
  height_min_cm: 150,
  height_max_cm: 185,
  weight_min_kg: 45,
  weight_max_kg: 90,
  qualifications: [],
  income_ranges: [],
  marital_statuses: [],
  current_locations: [],
  native_locations: [],
  castes: [],
  dhosam: [],
  rashi: [],
  star: [],
})

// -- Date of Birth max constraint (member must be = 18 years old) -------------
const maxDob = computed(() => {
  const d = new Date()
  d.setFullYear(d.getFullYear() - 18)
  return d.toISOString().split('T')[0]   // YYYY-MM-DD
})

function dobRule(v: string | null | undefined): true | string {
  if (!v) return true  // field is optional
  if (v > maxDob.value) return 'Member must be at least 18 years old'
  return true
}

// -- Range slider computed helpers ---------------------------------------------
const ageRange = computed({
  get: (): [number, number] => [prefForm.value.age_min ?? 22, prefForm.value.age_max ?? 35],
  set: (v: [number, number]) => { prefForm.value.age_min = v[0]; prefForm.value.age_max = v[1] },
})
const heightRange = computed({
  get: (): [number, number] => [prefForm.value.height_min_cm ?? 150, prefForm.value.height_max_cm ?? 185],
  set: (v: [number, number]) => { prefForm.value.height_min_cm = v[0]; prefForm.value.height_max_cm = v[1] },
})
const weightRange = computed({
  get: (): [number, number] => [prefForm.value.weight_min_kg ?? 45, prefForm.value.weight_max_kg ?? 90],
  set: (v: [number, number]) => { prefForm.value.weight_min_kg = v[0]; prefForm.value.weight_max_kg = v[1] },
})

// -- Helpers -------------------------------------------------------------------
function populateFormFromProfile(p: Profile | null | undefined) {
  if (!p) return
  const keys = Object.keys(form.value) as (keyof Profile)[]
  keys.forEach((k) => { if (k in p) (form.value as any)[k] = (p as any)[k] })
  // Also restore the display name from the profile response (belt-and-suspenders
  // fallback in case authStore.user hasn't resolved yet on remount)
  if (p.full_name) fullName.value = p.full_name
  // Auto-fill mobile from the user account phone if not set on the profile
  if (!form.value.mobile && authStore.user?.phone) {
    form.value.mobile = authStore.user.phone
  }
}

async function populatePrefForm(p: Profile | null | undefined) {
  if (!p) return
  try {
    const pref = await preferencesApi.get(p.id)
    Object.assign(prefForm.value, pref)
  } catch {
    // 404 = no preferences set yet � ignore
  }
}

/** Resolve presigned GET URLs for all currently known photo keys. */
async function loadPhotoUrls(keys: string[]) {
  for (const key of keys) {
    if (photoUrls[key]) continue   // already loaded
    try {
      const { url } = await filesApi.presignGet(key)
      photoUrls[key] = url
    } catch {
      // S3 not configured / key invalid � leave empty so spinner shows
    }
  }
}

/** Resolve the member avatar URL from their auth profile. */
async function loadMemberAvatarUrl() {
  const key = authStore.user?.avatar_key
  if (!key) { memberAvatarUrl.value = null; return }
  try {
    const { url } = await filesApi.presignGet(key)
    memberAvatarUrl.value = url
  } catch {
    memberAvatarUrl.value = null
  }
}

/** Upload and register the member's profile picture (avatar). */
async function uploadMemberAvatar(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0]
  if (!file) return
  uploadingMemberAvatar.value = true
  try {
    const { upload_url, object_key } = await filesApi.presignAvatar({
      file_name: file.name,
      content_type: file.type,
      purpose: 'avatar',
    })
    await filesApi.putToS3(upload_url, file)
    await filesApi.registerAvatar(object_key)
    await authStore.fetchMe()
    const { url } = await filesApi.presignGet(object_key)
    memberAvatarUrl.value = url
    notify('Profile picture updated!')
  } catch {
    notify('Avatar upload failed. Cloud storage may not be configured.', 'warning')
  } finally {
    uploadingMemberAvatar.value = false
    if (avatarInput.value) avatarInput.value.value = ''
  }
}

/** Delete a photo from this profile. */
async function removePhoto(key: string) {
  if (!profileData.value) return
  deletingPhoto.value = key
  try {
    await filesApi.deletePhoto(profileData.value.id, key)
    form.value.photo_keys = (form.value.photo_keys ?? []).filter((k) => k !== key)
    delete photoUrls[key]
    await qc.invalidateQueries({ queryKey: ['my-profile'] })
    notify('Photo removed.')
  } catch {
    notify('Failed to remove photo.', 'error')
  } finally {
    deletingPhoto.value = null
  }
}

// -- Watchers -----------------------------------------------------------------
watch(profileData, async (p) => {
  populateFormFromProfile(p)
  if (p?.photo_keys?.length) loadPhotoUrls(p.photo_keys)
  if (p?.horoscope_key) {
    try {
      const { url } = await filesApi.presignGet(p.horoscope_key)
      horoscopeUrl.value = url
    } catch { horoscopeUrl.value = null }
  } else {
    horoscopeUrl.value = null
  }
  // Auto-geocode existing birth place so coordinates are ready
  if (p?.birth_place && !birthPlaceCoords.value) {
    geocodeBirthPlace(p.birth_place)
  }
}, { immediate: true })

watch(authUser, (u) => {
  if (u?.full_name) fullName.value = u.full_name
  loadMemberAvatarUrl()
}, { immediate: true })

watch(profileData, populatePrefForm, { immediate: true })

// Backup: populate from cache on mount in case the immediate watcher
// fired before TanStack Query had resolved the cached value into the ref.
onMounted(() => {
  populateFormFromProfile(profileData.value)
  if (authStore.user?.full_name) fullName.value = authStore.user.full_name
  populatePrefForm(profileData.value)
  loadMemberAvatarUrl()
  loadTenantCastes()
  if (profileData.value?.photo_keys?.length) {
    loadPhotoUrls(profileData.value.photo_keys)
  }
})

// -- Utilities -----------------------------------------------------------------
function notify(message: string, color = 'success') {
  snack.value = { show: true, color, message }
}

/**
 * Create-or-update helper: if the user has no profile yet, POST to create it
 * first (with a minimal payload), then PATCH with the section data.
 * This avoids 404 errors when sections other than "Personal" are saved first.
 */
async function upsertMe(data: Partial<Profile>): Promise<void> {
  if (profileData.value) {
    await profilesApi.updateMe(data)
  } else {
    // Create a minimal profile first, then apply the section fields
    await profilesApi.create({ marital_status: 'never_married' as const, ...data })
    await qc.invalidateQueries({ queryKey: ['my-profile'] })
  }
}

// -- Save handlers -------------------------------------------------------------
async function savePersonal() {
  sec.value.personal = true
  try {
    await usersApi.updateMe({ full_name: fullName.value })
    const exists = !!profileData.value
    const payload = {
      gender: form.value.gender,
      height_cm: form.value.height_cm,
      weight_kg: form.value.weight_kg,
      complexion: form.value.complexion,
      blood_group: form.value.blood_group,
      disabilities: form.value.disabilities || null,
      marital_status: form.value.marital_status,
      mother_tongue: form.value.mother_tongue,
      religion: form.value.religion,
      caste: form.value.caste,
      sub_caste: form.value.sub_caste,
    }
    if (exists) {
      await profilesApi.updateMe(payload)
    } else {
      await profilesApi.create({ ...payload, date_of_birth: form.value.date_of_birth ?? undefined })
    }
    await qc.invalidateQueries({ queryKey: ['my-profile'] })
    notify('Personal details saved!')
  } catch {
    notify('Failed to save personal details.', 'error')
  } finally {
    sec.value.personal = false
  }
}

async function saveBirth() {
  sec.value.birth = true
  try {
    await upsertMe({
      date_of_birth: form.value.date_of_birth,
      time_of_birth: form.value.time_of_birth,
      birth_place: form.value.birth_place,
      rashi: form.value.rashi,
      star: form.value.star,
      dhosam: form.value.dhosam,
    })
    await qc.invalidateQueries({ queryKey: ['my-profile'] })
    notify('Birth details saved!')
  } catch {
    notify('Failed to save birth details.', 'error')
  } finally {
    sec.value.birth = false
  }
}

async function saveProfessional() {
  sec.value.professional = true
  try {
    await upsertMe({
      qualification: form.value.qualification,
      profession: form.value.profession,
      working_at: form.value.working_at,
      income_range: form.value.income_range,
    })
    await qc.invalidateQueries({ queryKey: ['my-profile'] })
    notify('Professional details saved!')
  } catch {
    notify('Failed to save professional details.', 'error')
  } finally {
    sec.value.professional = false
  }
}

async function saveFamily() {
  sec.value.family = true
  try {
    await upsertMe({
      father_name: form.value.father_name,
      father_occupation: form.value.father_occupation,
      mother_name: form.value.mother_name,
      mother_occupation: form.value.mother_occupation,
      siblings_details: form.value.siblings_details,
    })
    await qc.invalidateQueries({ queryKey: ['my-profile'] })
    notify('Family details saved!')
  } catch {
    notify('Failed to save family details.', 'error')
  } finally {
    sec.value.family = false
  }
}

/** Normalise a phone number to E.164. Bare 10-digit Indian numbers get +91. */
function toE164(num: string | null | undefined): string | null {
  if (!num) return null
  const clean = num.replace(/[\s\-\(\)]/g, '')
  if (/^[6-9]\d{9}$/.test(clean)) return '+91' + clean
  return clean
}

async function saveContact() {
  sec.value.contact = true
  try {
    await upsertMe({
      mobile: toE164(form.value.mobile),
      whatsapp: toE164(form.value.whatsapp),
      native_place: form.value.native_place,
      current_location: form.value.current_location,
      city: form.value.city,
      state: form.value.state,
    })
    await qc.invalidateQueries({ queryKey: ['my-profile'] })
    notify('Contact details saved!')
  } catch {
    notify('Failed to save contact details.', 'error')
  } finally {
    sec.value.contact = false
  }
}

async function savePrivacy() {
  sec.value.privacy = true
  try {
    await upsertMe({
      photo_visible: form.value.photo_visible,
      birth_visible: form.value.birth_visible,
      professional_visible: form.value.professional_visible,
      family_visible: form.value.family_visible,
      contact_visible: form.value.contact_visible,
      horoscope_visible: form.value.horoscope_visible,
    })
    await qc.invalidateQueries({ queryKey: ['my-profile'] })
    notify('Privacy settings saved!')
  } catch {
    notify('Failed to save privacy settings.', 'error')
  } finally {
    sec.value.privacy = false
  }
}

async function savePreferences() {
  if (!profileData.value) return
  sec.value.prefs = true
  try {
    await preferencesApi.upsert(profileData.value.id, prefForm.value)
    notify('Partner preferences saved!')
  } catch {
    notify('Failed to save partner preferences.', 'error')
  } finally {
    sec.value.prefs = false
  }
}

async function uploadHoroscope() {
  // v-file-input without `multiple` emits a single File (not File[]).
  const file = Array.isArray(horoscopeFile.value)
    ? horoscopeFile.value[0]
    : horoscopeFile.value
  if (!file || !profileData.value) return
  // Ensure a consistent content-type for both the presign and the S3 PUT.
  // Some browsers leave file.type empty for certain file extensions.
  const contentType = file.type || 'application/pdf'
  try {
    const { upload_url, object_key } = await profilesApi.presign({
      file_name: file.name,
      content_type: contentType,
      upload_purpose: 'horoscope',
    })
    // Use the same content-type for the PUT so the S3 signature matches.
    const s3Res = await fetch(upload_url, {
      method: 'PUT',
      body: file,
      headers: { 'Content-Type': contentType },
    })
    if (!s3Res.ok) {
      throw new Error(`S3 upload failed: ${s3Res.status} ${s3Res.statusText}`)
    }
    await profilesApi.registerMedia(profileData.value.id, object_key, 'horoscope')
    form.value.horoscope_key = object_key
    // Bust the TanStack Query cache for this profile so that viewing it in
    // ProfileDetailView always shows the new horoscope_key immediately.
    await qc.invalidateQueries({ queryKey: ['my-profile'] })
    await qc.invalidateQueries({ queryKey: ['profile', profileData.value.id] })
    notify('Horoscope uploaded successfully!')
    try {
      const { url } = await filesApi.presignGet(object_key)
      horoscopeUrl.value = url
    } catch { horoscopeUrl.value = null }
  } catch {
    notify('Horoscope upload failed. Cloud storage may not be configured.', 'warning')
  }
}

async function generateHoroscope() {
  if (!profileData.value) return
  const dob = form.value.date_of_birth!
  const tob = form.value.time_of_birth!
  const coords = birthPlaceCoords.value!
  generatingHoroscope.value = true
  try {
    const latitude = coords.lat
    const longitude = coords.lng

    // Call horoscope generation API
    const pdfRes = await fetch('https://niyathi.varanbook.in/api/v1/horoscope/pdf', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        birth_data: {
          full_name: fullName.value || 'Member',
          father_name: form.value.father_name || '',
          mother_name: form.value.mother_name || '',
          latitude,
          longitude,
          date_of_birth: dob,
          time_of_birth: tob.length === 5 ? tob + ':00' : tob,
        },
      }),
    })
    if (!pdfRes.ok) throw new Error(`Horoscope API failed: ${pdfRes.status}`)
    const pdfBlob = await pdfRes.blob()
    const pdfFile = new File([pdfBlob], `horoscope_${dob}.pdf`, { type: 'application/pdf' })

    // Upload to S3 via existing presign flow
    const { upload_url, object_key } = await profilesApi.presign({
      file_name: pdfFile.name,
      content_type: 'application/pdf',
      upload_purpose: 'horoscope',
    })
    const s3Res = await fetch(upload_url, {
      method: 'PUT',
      body: pdfFile,
      headers: { 'Content-Type': 'application/pdf' },
    })
    if (!s3Res.ok) throw new Error(`S3 upload failed: ${s3Res.status}`)
    await profilesApi.registerMedia(profileData.value.id, object_key, 'horoscope')
    form.value.horoscope_key = object_key
    await qc.invalidateQueries({ queryKey: ['my-profile'] })
    await qc.invalidateQueries({ queryKey: ['profile', profileData.value.id] })
    notify('Horoscope generated and uploaded successfully!')
    try {
      const { url } = await filesApi.presignGet(object_key)
      horoscopeUrl.value = url
    } catch { horoscopeUrl.value = null }
  } catch (err) {
    notify('Failed to generate horoscope. Please try again or upload manually.', 'error')
  } finally {
    generatingHoroscope.value = false
    horoscopeConfirmDialog.value = false
    horoscopeAction.value = null
  }
}

const canGenerateHoroscope = computed(() =>
  !!form.value.date_of_birth && !!form.value.time_of_birth && !!form.value.birth_place && !!birthPlaceCoords.value
)

async function uploadPhotos(e: Event) {
  if (!profileData.value) return
  const files = Array.from((e.target as HTMLInputElement).files ?? [])
  if (!files.length) return
  const existing = form.value.photo_keys?.length ?? 0
  const allowed = Math.min(files.length, 10 - existing)
  let uploaded = 0
  for (const file of files.slice(0, allowed)) {
    try {
      const { upload_url, object_key } = await profilesApi.presign({
        file_name: file.name,
        content_type: file.type,
        upload_purpose: 'profile_photo',
      })
      await fetch(upload_url, { method: 'PUT', body: file, headers: { 'Content-Type': file.type } })
      await profilesApi.registerMedia(profileData.value.id, object_key, 'profile_photo')
      form.value.photo_keys = [...(form.value.photo_keys ?? []), object_key]
      // Immediately resolve the presigned GET URL so the thumbnail displays
      try {
        const { url } = await filesApi.presignGet(object_key)
        photoUrls[object_key] = url
      } catch { /* S3 not configured � thumbnail will show spinner */ }
      uploaded++
    } catch {
      notify('Photo upload failed. Cloud storage may not be configured.', 'warning')
      break
    }
  }
  if (uploaded > 0) {
    await qc.invalidateQueries({ queryKey: ['my-profile'] })
    notify(`${uploaded} photo(s) uploaded!`)
  }
}

// -- Dropdown options ----------------------------------------------------------
const genderOptions = [
  { title: 'Male', value: 'male' },
  { title: 'Female', value: 'female' },
  { title: 'Other', value: 'other' },
]

const maritalOptions = [
  { title: 'Never Married', value: 'never_married' },
  { title: 'Divorced', value: 'divorced' },
  { title: 'Widowed', value: 'widowed' },
  { title: 'Awaiting Divorce', value: 'awaiting_divorce' },
]

const motherTongueOptions = [
  'Tamil', 'Telugu', 'Kannada', 'Malayalam', 'Hindi',
  'English', 'Marathi', 'Bengali', 'Gujarati', 'Punjabi', 'Others',
]

const religionOptions = [
  'Hindu', 'Muslim', 'Christian', 'Jain', 'Buddhist', 'Sikh', 'Others',
]

const rashiOptions = [
  { title: 'Mesha (Aries)', value: 'mesha' },
  { title: 'Vrishabha (Taurus)', value: 'vrishabha' },
  { title: 'Mithuna (Gemini)', value: 'mithuna' },
  { title: 'Karka (Cancer)', value: 'karka' },
  { title: 'Simha (Leo)', value: 'simha' },
  { title: 'Kanya (Virgo)', value: 'kanya' },
  { title: 'Tula (Libra)', value: 'tula' },
  { title: 'Vrishchika (Scorpio)', value: 'vrishchika' },
  { title: 'Dhanu (Sagittarius)', value: 'dhanu' },
  { title: 'Makara (Capricorn)', value: 'makara' },
  { title: 'Kumbha (Aquarius)', value: 'kumbha' },
  { title: 'Meena (Pisces)', value: 'meena' },
]

const starOptions = [
  { title: 'Ashwini', value: 'ashwini' },
  { title: 'Bharani', value: 'bharani' },
  { title: 'Krittika', value: 'krittika' },
  { title: 'Rohini', value: 'rohini' },
  { title: 'Mrigashira', value: 'mrigashira' },
  { title: 'Ardra', value: 'ardra' },
  { title: 'Punarvasu', value: 'punarvasu' },
  { title: 'Pushya', value: 'pushya' },
  { title: 'Ashlesha', value: 'ashlesha' },
  { title: 'Magha', value: 'magha' },
  { title: 'Purva Phalguni', value: 'purva_phalguni' },
  { title: 'Uttara Phalguni', value: 'uttara_phalguni' },
  { title: 'Hasta', value: 'hasta' },
  { title: 'Chitra', value: 'chitra' },
  { title: 'Swati', value: 'swati' },
  { title: 'Vishakha', value: 'vishakha' },
  { title: 'Anuradha', value: 'anuradha' },
  { title: 'Jyeshtha', value: 'jyeshtha' },
  { title: 'Moola', value: 'moola' },
  { title: 'Purva Ashadha', value: 'purva_ashadha' },
  { title: 'Uttara Ashadha', value: 'uttara_ashadha' },
  { title: 'Shravana', value: 'shravana' },
  { title: 'Dhanishtha', value: 'dhanishtha' },
  { title: 'Shatabhisha', value: 'shatabhisha' },
  { title: 'Purva Bhadrapada', value: 'purva_bhadrapada' },
  { title: 'Uttara Bhadrapada', value: 'uttara_bhadrapada' },
  { title: 'Revati', value: 'revati' },
]

const dhosamOptions = [
  { title: 'None', value: 'none' },
  { title: 'Chevvai Dhosam', value: 'chevvai' },
  { title: 'Rahu Dhosam', value: 'rahu' },
  { title: 'Kethu Dhosam', value: 'kethu' },
  { title: 'Shani Dhosam', value: 'shani' },
  { title: 'Multiple', value: 'multiple' },
]

const qualificationOptions = [
  { title: 'Below 10th', value: 'below_10th' },
  { title: 'SSLC (10th)', value: 'sslc' },
  { title: 'HSC (12th)', value: 'hsc' },
  { title: 'Diploma', value: 'diploma' },
  { title: "Bachelor's Degree", value: 'bachelor' },
  { title: "Master's Degree", value: 'master' },
  { title: 'Doctorate (PhD)', value: 'doctorate' },
  { title: 'Professional (CA / CS / ICWA)', value: 'professional' },
  { title: 'Other', value: 'other' },
]

const incomeOptions = [
  { title: 'Below 2 Lakh / year', value: 'below_2l' },
  { title: '2 � 5 Lakh / year', value: '2_to_5l' },
  { title: '5 � 10 Lakh / year', value: '5_to_10l' },
  { title: '10 � 20 Lakh / year', value: '10_to_20l' },
  { title: '20 � 50 Lakh / year', value: '20_to_50l' },
  { title: 'Above 50 Lakh / year', value: 'above_50l' },
]

const complexionOptions = [
  { title: 'Very Fair', value: 'very_fair' },
  { title: 'Fair', value: 'fair' },
  { title: 'Wheatish', value: 'wheatish' },
  { title: 'Wheatish Brown', value: 'wheatish_brown' },
  { title: 'Dark', value: 'dark' },
]

const bloodGroupOptions = [
  { title: 'A+', value: 'A+' },
  { title: 'A-', value: 'A-' },
  { title: 'B+', value: 'B+' },
  { title: 'B-', value: 'B-' },
  { title: 'AB+', value: 'AB+' },
  { title: 'AB-', value: 'AB-' },
  { title: 'O+', value: 'O+' },
  { title: 'O-', value: 'O-' },
]
</script>

<style scoped>
.sidebar-avatar-wrap {
  position: relative;
  width: 102px;
  height: 102px;
}
.sidebar-progress {
  position: absolute;
  inset: 0;
}
.sidebar-avatar {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
}
</style>
