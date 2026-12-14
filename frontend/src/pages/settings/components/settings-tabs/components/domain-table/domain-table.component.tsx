import { ApartmentOutlined } from '@ant-design/icons';
import { Button, Flex, Typography } from 'antd';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ListTable } from '@/components/list-table/list-table.component.tsx';

import { useModal } from '@/hooks/use-modal';
import {
    type GetDomainsItem,
    useGetDomainsQuery,
    useRemoveDomainMutation,
} from '@/store/api/services/generated/configurationDomainsApi.ts';
import { dispatchMessage } from '@/utils/feedback.ts';
import { CreateDomainModal } from './domain-form-modal.component';
import { CreateDomainMigrateModal } from './domain-migrate-modal.component';
import styles from './domain-table.module.scss';
import { getDomainTableColumns } from './domain-table-columns';

export function DomainTable() {
    const { t } = useTranslation();
    const domainsQuery = useGetDomainsQuery(undefined);
    const { data: { domains = [] } = {} } = domainsQuery;
    const { isVisible, handleOpen, handleClose } = useModal();
    const {
        isVisible: migrateModalVisible,
        handleOpen: handleOpenMigrate,
        handleClose: handleCloseMigrate,
    } = useModal();
    const [onRemoveDomain] = useRemoveDomainMutation();
    const [mode, setMode] = useState<'create' | 'edit'>('create');
    const [initial, setInitial] = useState<GetDomainsItem | undefined>(undefined);
    const [migrateFrom, setMigrateFrom] = useState<GetDomainsItem | undefined>(undefined);

    const handleAdd = () => {
        setMode('create');
        setInitial(undefined);
        handleOpen();
    };

    const handleEdit = (tag: GetDomainsItem) => () => {
        setMode('edit');
        setInitial(tag);
        handleOpen();
    };

    const handleRemove = async (domain: GetDomainsItem) => {
        try {
            if (domain.abstract_data_product_count > 0) {
                setMigrateFrom(domain);
                handleOpenMigrate();
            } else {
                const deletionPending = await onRemoveDomain(domain.id).unwrap();
                dispatchMessage(
                    deletionPending
                        ? {
                              content: t('Domain marked for deletion, waiting for provisioners to clean up'),
                              type: 'info',
                          }
                        : { content: t('Domain removed successfully'), type: 'success' },
                );
            }
        } catch (_error) {
            dispatchMessage({ content: t('Could not remove Domain'), type: 'error' });
        }
    };

    const columns = getDomainTableColumns({ t, handleRemove, handleEdit });

    return (
        <Flex vertical gap="large">
            <Flex justify="space-between" align="center">
                <Typography.Title level={3}>{t('Domains')}</Typography.Title>
                <Button className={styles.formButton} type="primary" onClick={handleAdd}>
                    {t('Add Domain')}
                </Button>
            </Flex>
            <ListTable<GetDomainsItem>
                query={domainsQuery}
                dataSource={domains}
                columns={columns}
                subject={t('Domains')}
                emptyState={{
                    icon: <ApartmentOutlined />,
                    title: t('No Domains yet'),
                    description: t('Domains group Data Products by the part of the business that owns them.'),
                }}
                rowKey={(record) => record.id}
                rowHoverable
                rowClassName={() => 'editable-row'}
                size="small"
            />
            {isVisible && (mode === 'create' || initial) && (
                <CreateDomainModal isOpen={isVisible} onClose={handleClose} mode={mode} initial={initial} />
            )}
            {migrateModalVisible && migrateFrom && (
                <CreateDomainMigrateModal
                    isOpen={migrateModalVisible}
                    onClose={handleCloseMigrate}
                    migrateFrom={migrateFrom}
                />
            )}
        </Flex>
    );
}
