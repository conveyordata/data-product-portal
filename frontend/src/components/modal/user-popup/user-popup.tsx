import { TeamOutlined } from '@ant-design/icons';
import { Input, List, Modal, Select, Typography } from 'antd';
import { useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { EmptyState, emptyStateQueryProps, searchFilter } from '@/components/empty-state/empty-state.component.tsx';

import type { Role } from '@/store/api/services/generated/authorizationRolesApi.ts';
import { type UsersGet, useGetUsersQuery } from '@/store/api/services/generated/usersApi.ts';
import styles from './user-popup.module.scss';

type Props = {
    onClose: () => void;
    isOpen: boolean;
    isLoading: boolean;
    userIdsToHide?: string[];
    userId?: string;
    roles: Role[];
    item: {
        action: (user: UsersGet, role_id: string) => void;
        label: string;
    };
};

const handleUserListFilter = (users: UsersGet[], searchTerm: string) => {
    return users.filter((user) => {
        return (
            user.email.toLowerCase().includes(searchTerm.toLowerCase()) ||
            `${user.first_name} ${user.last_name}`.toLowerCase().includes(searchTerm.toLowerCase())
        );
    });
};

export function UserPopup({ onClose, isOpen, roles, item, isLoading, userIdsToHide, userId }: Props) {
    const { t } = useTranslation();
    const usersQuery = useGetUsersQuery();
    const { data: { users = [] } = {}, isFetching: isFetchingUsers } = usersQuery;

    const [searchTerm, setSearchTerm] = useState<string>('');
    const preselected = users.find(({ id }) => id === userId)?.email;

    useEffect(() => {
        if (preselected) setSearchTerm(preselected);
    }, [preselected]);

    const filteredUsers = useMemo(() => {
        const filteredOutHiddenUsers = users.filter((user) => !userIdsToHide?.includes(user.id)) ?? [];
        return searchTerm ? handleUserListFilter(filteredOutHiddenUsers, searchTerm) : filteredOutHiddenUsers;
    }, [userIdsToHide, users, searchTerm]);

    return (
        <Modal
            title={t('Add User')}
            onCancel={onClose}
            open={isOpen}
            footer={(_, { CancelBtn }) => <CancelBtn />}
            centered
        >
            <Input.Search
                data-cy="user-popup-search"
                placeholder={t('Search users by email or name')}
                allowClear
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
            />
            <div className={styles.userList}>
                <List
                    loading={isLoading || isFetchingUsers}
                    size="large"
                    locale={{
                        emptyText: (
                            <EmptyState
                                size="small"
                                icon={<TeamOutlined />}
                                title={t('No users to add')}
                                description={t('Everyone who can be added here already has a role.')}
                                subject={t('users')}
                                filter={searchFilter(searchTerm, setSearchTerm)}
                                {...emptyStateQueryProps(usersQuery)}
                            />
                        ),
                    }}
                    rowKey={(user) => user.id}
                    dataSource={filteredUsers}
                    renderItem={(user) => {
                        return (
                            <List.Item key={user.id} data-cy="user-popup-item">
                                <List.Item.Meta
                                    title={
                                        <Typography.Text
                                            className={styles.userName}
                                        >{`${user.first_name} ${user.last_name}`}</Typography.Text>
                                    }
                                    description={<Typography.Link>{user.email}</Typography.Link>}
                                />

                                <Select
                                    className={styles.roleDropdown}
                                    placeholder={t('Select a role')}
                                    disabled={isLoading || isFetchingUsers}
                                    loading={isLoading || isFetchingUsers}
                                    onSelect={(roleId: string) => item.action(user, roleId)} // Pass user and selected roleId
                                >
                                    {roles.map((role: Role) => (
                                        <Select.Option key={role.id} value={role.id}>
                                            {role.name}
                                        </Select.Option>
                                    ))}
                                </Select>
                            </List.Item>
                        );
                    }}
                />
            </div>
        </Modal>
    );
}
