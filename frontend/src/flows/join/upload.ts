import { filesApi, profilesApi } from '@/api/profiles'

/** Uploads a file to the profile and returns its key. */
export async function uploadFor(
  profileId: string,
  purpose: 'profile_photo' | 'horoscope',
  file: File,
): Promise<string> {
  const { upload_url, object_key } = await profilesApi.presign({
    file_name: file.name,
    content_type: file.type,
    upload_purpose: purpose,
  })
  await filesApi.putToS3(upload_url, file)
  await profilesApi.registerMedia(profileId, object_key, purpose)
  return object_key
}
