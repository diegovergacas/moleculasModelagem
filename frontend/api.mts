type Method = 'GET' | 'POST' | 'PUT'

export async function api<T = unknown>(path: string, method: Method = 'GET', data?: object): Promise<T> {
  const multipart = data instanceof FormData
  const response = await fetch('/api/' + path, {
    method,
    headers: data && !multipart ? { 'Content-Type': 'application/json' } : undefined,
    body: multipart ? data : data && JSON.stringify(data),
  })
  const payload = await response.json()
  if (!response.ok) {
    throw new Error(typeof payload.error === 'string' ? payload.error : 'Não foi possível concluir a operação.')
  }
  return payload as T
}
