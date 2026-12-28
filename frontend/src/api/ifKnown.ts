/** Servers from before this address answer 404, and then this is null. Remove with them. */
export async function ifKnown<T>(answer: Promise<T>): Promise<T | null> {
  try {
    return await answer
  } catch (error: any) {
    if (error?.response?.status === 404) return null
    throw error
  }
}
