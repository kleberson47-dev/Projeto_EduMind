import { Provider } from 'react-redux'
import { RouterProvider } from 'react-router-dom'

import { appRouter } from './router'
import { store } from './utils/redux/store'

function App() {
  return (
    <Provider store={store}>
      <RouterProvider router={appRouter} />
    </Provider>
  )
}

export default App
