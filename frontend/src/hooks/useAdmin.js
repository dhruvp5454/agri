import { useApi } from './useApi'
import { adminpanel } from '../services/adminpanel'

/**
 * The two things every admin screen needs before it can render: who this administrator is
 * (their remits, straight from Django) and the option lists the filters read from.
 *
 * Remits are not a UI trick. The same check runs on the server for every endpoint, so a
 * button this hook hides is only a button that would have answered HTTP 403.
 */
export function useAdminAccess() {
  const me = useApi(() => adminpanel.me(), [])
  const options = useApi(() => adminpanel.options(), [])
  const remit = me.data?.remit || {}

  return {
    me,
    options,
    who: me.data || {},
    remit,
    can: (key) => Boolean(remit[key]),
    reload: () => {
      me.reload()
      options.reload()
    },
  }
}

export default useAdminAccess
