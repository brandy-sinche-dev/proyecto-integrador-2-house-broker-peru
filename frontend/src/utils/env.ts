export const isTestEnv = (): boolean => {
  const g = globalThis as { process?: { env?: { NODE_ENV?: string } } }
  return g.process?.env?.NODE_ENV === 'test' || import.meta.env.MODE === 'test'
}
