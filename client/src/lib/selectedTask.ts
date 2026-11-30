import { createContext, useContext } from 'react';

// Id of the task whose description is showing in the side panel right now (null when the
// panel shows something else or is closed). A context so rows can highlight themselves
// without threading a prop through every view.
const SelectedTaskContext = createContext<string | null>(null);

const useSelectedTaskId = () => useContext(SelectedTaskContext);

export { SelectedTaskContext, useSelectedTaskId };
