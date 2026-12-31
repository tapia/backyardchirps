import client from './client.js'

export async function fetchServerStatus() {
  const { data } = await client.get('/api/server-status/')
  return data
}

export async function acknowledgeMicrophoneOutages() {
  const { data } = await client.post('/api/server-status/microphone/acknowledge/')
  return data
}
