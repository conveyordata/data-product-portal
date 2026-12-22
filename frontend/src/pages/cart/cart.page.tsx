import { PlusOutlined, ShopOutlined, ShoppingCartOutlined, UnorderedListOutlined } from '@ant-design/icons';
import { Button, Col, Flex, Row } from 'antd';
import posthog from 'posthog-js';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSelector } from 'react-redux';
import { Link } from 'react-router';
import dataProductOutlineIcon from '@/assets/icons/outline-icons/data-product-outline-icon.svg?react';
import ExplorationOutlineIcon from '@/assets/icons/outline-icons/exploration-outline-icon.svg?react';
import { CardSelection } from '@/components/card-selection/card-selection.tsx';
import { EmptyState } from '@/components/empty-state/empty-state.component.tsx';
import { CustomSvgIconLoader } from '@/components/icons/custom-svg-icon-loader/custom-svg-icon-loader.component.tsx';
import { useBreadcrumbs } from '@/components/layout/navbar/breadcrumbs/breadcrumb.context.tsx';
import { PosthogEvents } from '@/constants/posthog.constants.ts';
import { CartOverview } from '@/pages/cart/components/cart-overview.component.tsx';
import { ExistingDataProductForm } from '@/pages/cart/components/existing-data-product-form.tsx';
import { ExistingExplorationForm } from '@/pages/cart/components/existing-exploration-form.tsx';
import { NewDataProductForm } from '@/pages/cart/components/new-data-product-form.tsx';
import { NewExplorationForm } from '@/pages/cart/components/new-exploration-form.tsx';
import { useAppDispatch } from '@/store';
import { AssignmentFilter, useGetOutputPortsQuery } from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import {
    DataProductChoiceOptions,
    ExistingOrNew,
    removeOutputPortFromCart,
    selectAccessModeForOutputPortInCart,
    selectCartDataProductTypeChoice,
    selectCartExistingOrNewChoice,
    selectCartOutputPortIds,
    selectCartOutputPorts,
    setCartExplorationChoices,
} from '@/store/features/cart/cart-slice.ts';
import { ApplicationPaths } from '@/types/navigation.ts';

function ExplorationsCart() {
    const { t } = useTranslation();
    const dispatch = useAppDispatch();
    const dataProductTypeChoice = useSelector(selectCartDataProductTypeChoice);
    const existingOrNewChoice = useSelector(selectCartExistingOrNewChoice);
    const clearSelectedIds = useCallback(() => {
        setSelectedDataProductId(undefined);
        setSelectedExplorationId(undefined);
    }, []);

    const setDataProductTypeChoice = useCallback(
        (choice: DataProductChoiceOptions | null) => {
            clearSelectedIds();
            posthog.capture(PosthogEvents.CART_DATA_PRODUCT_OR_EXPLORATION_CHOICE, { choice });
            dispatch(setCartExplorationChoices({ dataProductTypeChoice: choice, existingOrNewChoice: null }));
        },
        [clearSelectedIds, dispatch],
    );
    const setExistingOrNewChoice = useCallback(
        (choice: ExistingOrNew | null) => {
            clearSelectedIds();
            posthog.capture(PosthogEvents.CART_EXISTING_OR_NEW_CHOICE, { choice });
            dispatch(setCartExplorationChoices({ dataProductTypeChoice, existingOrNewChoice: choice }));
        },
        [clearSelectedIds, dispatch, dataProductTypeChoice],
    );
    const [selectedDataProductId, setSelectedDataProductId] = useState<string | undefined>(undefined);
    const [selectedExplorationId, setSelectedExplorationId] = useState<string | undefined>(undefined);
    const { setBreadcrumbs } = useBreadcrumbs();
    useEffect(() => {
        setBreadcrumbs([
            {
                title: (
                    <>
                        <ShopOutlined /> {t('Marketplace')}
                    </>
                ),
                path: ApplicationPaths.Marketplace,
            },
            {
                title: (
                    <>
                        <ShoppingCartOutlined /> {t('Cart')}
                    </>
                ),
            },
        ]);
    }, [setBreadcrumbs, t]);

    const {
        data: { output_ports: outputPorts = [] } = {},
        isFetching: fetchingOutputPorts,
        isSuccess,
    } = useGetOutputPortsQuery(AssignmentFilter.All);
    const cartOutputPortIds = useSelector(selectCartOutputPortIds);
    const cartItems = useSelector(selectCartOutputPorts);

    useEffect(() => {
        if (!isSuccess || cartOutputPortIds.length === 0) {
            return;
        }

        const availableOutputPortIds = new Set(outputPorts.map((outputPort) => outputPort.id));
        const staleCartOutputPortIds = cartOutputPortIds.filter(
            (outputPortId) => !availableOutputPortIds.has(outputPortId),
        );

        staleCartOutputPortIds.forEach((outputPortId) => {
            dispatch(removeOutputPortFromCart({ outputPortId }));
        });
    }, [cartOutputPortIds, dispatch, isSuccess, outputPorts]);

    useEffect(() => {
        if (!isSuccess) {
            return;
        }

        cartItems.forEach(({ outputPortId, accessModeId }) => {
            const outputPort = outputPorts.find(({ id }) => id === outputPortId);
            if (accessModeId && outputPort && !outputPort.access_modes.some(({ id }) => id === accessModeId)) {
                dispatch(selectAccessModeForOutputPortInCart({ outputPortId, accessModeId: undefined }));
            }
        });
    }, [cartItems, dispatch, isSuccess, outputPorts]);

    const cartOutputPorts = useMemo(() => {
        if (cartOutputPortIds.length === 0) {
            return [];
        }
        return outputPorts?.filter((outputPort) => cartOutputPortIds.includes(outputPort.id));
    }, [outputPorts, cartOutputPortIds]);
    const hasMissingAccessMode = useMemo(
        () =>
            cartItems.some(({ outputPortId, accessModeId }) => {
                const outputPort = outputPorts.find(({ id }) => id === outputPortId);
                return (
                    outputPort !== undefined &&
                    outputPort.access_modes.length > 0 &&
                    !outputPort.access_modes.some(({ id }) => id === accessModeId)
                );
            }),
        [cartItems, outputPorts],
    );
    const form = useMemo(() => {
        if (!dataProductTypeChoice || !existingOrNewChoice) {
            return null;
        }
        if (dataProductTypeChoice === DataProductChoiceOptions.data_product) {
            if (existingOrNewChoice === ExistingOrNew.existing) {
                return (
                    <ExistingDataProductForm
                        setSelectedDataProductId={setSelectedDataProductId}
                        hasMissingAccessMode={hasMissingAccessMode}
                    />
                );
            }
            if (existingOrNewChoice === ExistingOrNew.new) {
                return <NewDataProductForm hasMissingAccessMode={hasMissingAccessMode} />;
            }
        }
        if (dataProductTypeChoice === DataProductChoiceOptions.exploration) {
            if (existingOrNewChoice === ExistingOrNew.new) {
                return <NewExplorationForm hasMissingAccessMode={hasMissingAccessMode} />;
            }
            if (existingOrNewChoice === ExistingOrNew.existing) {
                return (
                    <ExistingExplorationForm
                        setSelectedExplorationId={setSelectedExplorationId}
                        hasMissingAccessMode={hasMissingAccessMode}
                    />
                );
            }
        }
        return null;
    }, [dataProductTypeChoice, existingOrNewChoice, hasMissingAccessMode]);
    if (cartOutputPortIds?.length === 0) {
        return (
            <EmptyState
                icon={<ShoppingCartOutlined />}
                title={t('Your cart is empty')}
                description={t('Add Output Ports from the Marketplace, then request access to them together.')}
                action={
                    <Link to={ApplicationPaths.Marketplace}>
                        <Button type="primary">{t('Browse Marketplace')}</Button>
                    </Link>
                }
            />
        );
    }
    return (
        <Row gutter={16}>
            <Col span={16}>
                <Flex vertical gap="medium">
                    <CardSelection
                        value={dataProductTypeChoice}
                        onChange={setDataProductTypeChoice}
                        options={[
                            {
                                title: t('I want to explore this data'),
                                description: t('I need a one-time answer or personal sandbox'),
                                icon: <ExplorationOutlineIcon />,
                                value: DataProductChoiceOptions.exploration,
                                dataCy: 'checkout-explore-data',
                            },
                            {
                                title: t('I want to build Data Products'),
                                description: t('I want to transform, govern and share data with others'),
                                icon: (
                                    <CustomSvgIconLoader
                                        iconComponent={dataProductOutlineIcon}
                                        color={
                                            dataProductTypeChoice === DataProductChoiceOptions.data_product
                                                ? 'primary'
                                                : 'dark'
                                        }
                                    />
                                ),
                                value: DataProductChoiceOptions.data_product,
                                dataCy: 'checkout-build-data-products',
                            },
                        ]}
                    />
                    {dataProductTypeChoice && (
                        <CardSelection
                            value={existingOrNewChoice}
                            onChange={setExistingOrNewChoice}
                            options={[
                                {
                                    title: t('Create a new {{dataProductChoice}}', {
                                        dataProductChoice:
                                            dataProductTypeChoice === DataProductChoiceOptions.data_product
                                                ? t('Data Product')
                                                : t('Exploration'),
                                    }),
                                    icon: <PlusOutlined />,
                                    value: ExistingOrNew.new,
                                    dataCy: 'checkout-create-new',
                                },
                                {
                                    title: t('Select an existing {{dataProductChoice}}', {
                                        dataProductChoice:
                                            dataProductTypeChoice === DataProductChoiceOptions.data_product
                                                ? t('Data Product')
                                                : t('Exploration'),
                                    }),
                                    icon: <UnorderedListOutlined />,
                                    value: ExistingOrNew.existing,
                                    dataCy: 'checkout-select-existing',
                                },
                            ]}
                        />
                    )}
                    {form}
                </Flex>
            </Col>
            <Col span={8} style={{ position: 'sticky', top: 0, alignSelf: 'flex-start' }}>
                <CartOverview
                    loading={fetchingOutputPorts}
                    cartOutputPorts={cartOutputPorts}
                    selectedDataProductId={selectedDataProductId}
                    selectedExplorationId={selectedExplorationId}
                    dataProductTypeChoice={dataProductTypeChoice}
                />
            </Col>
        </Row>
    );
}

export default ExplorationsCart;
