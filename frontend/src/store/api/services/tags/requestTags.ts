import { STATIC_TAG_ID, TagTypes } from '@/store/api/services/tag-types.ts';

export const requestListTags = [
    { type: TagTypes.PendingAction, id: STATIC_TAG_ID.LIST },
    { type: TagTypes.MyRequests, id: STATIC_TAG_ID.LIST },
];

export const requestForIdentityTags = (outputPorts: { output_port_id: string }[]) => [
    { type: TagTypes.OutputPort, id: STATIC_TAG_ID.LIST },
    ...outputPorts.flatMap(({ output_port_id: id }) => [
        { type: TagTypes.OutputPort, id },
        { type: TagTypes.History, id },
        { type: TagTypes.OutputPortInputPorts, id },
    ]),
    ...requestListTags,
];
