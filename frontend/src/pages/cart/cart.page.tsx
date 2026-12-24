import {
    PlusOutlined,
    ShopOutlined,
    ShoppingCartOutlined,
    UnorderedListOutlined,
    UserOutlined,
} from '@ant-design/icons';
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
import {
    cartNotAllowedText,
    getNotAllowedReason,
    NotAllowedReason,
    outputPortNotAllowedText,
} from '@/pages/cart/cart-consumers.ts';
import { CartOverview } from '@/pages/cart/components/cart-overview.component.tsx';
import { ExistingDataProductForm } from '@/pages/cart/components/existing-data-product-form.tsx';
import { ExistingExplorationForm } from '@/pages/cart/components/existing-exploration-form.tsx';
import { FormIssues } from '@/pages/cart/components/form-item-issues.tsx';
import { IdentityForm } from '@/pages/cart/components/identity-form.tsx';
import { NewDataProductForm } from '@/pages/cart/components/new-data-product-form.tsx';
import { NewExplorationForm } from '@/pages/cart/components/new-exploration-form.tsx';
import { useEndpointForEach } from '@/pages/cart/hooks/use-endpoint-for-each.ts';
import { useAppDispatch } from '@/store';
import { selectCurrentUser } from '@/store/api/services/auth-slice.ts';
import {
    AssignmentFilter,
    api as outputPortsApi,
    useGetOutputPortsQuery,
} from '@/store/api/services/generated/dataProductsOutputPortsApi.ts';
import {
    InputPortStatus,
    api as inputPortsApi,
    RenewalStatus,
} from '@/store/api/services/generated/dataProductsOutputPortsInputPortsApi.ts';
import {
    DataProductChoiceOptions,
    ExistingOrNew,
    removeOutputPortFromCart,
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
    const currentUser = useSelector(selectCurrentUser);
    const savedChoice = useSelector(selectCartDataProductTypeChoice);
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
            dispatch(setCartExplorationChoices({ dataProductTypeChoice: savedChoice, existingOrNewChoice: choice }));
        },
        [clearSelectedIds, dispatch, savedChoice],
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
    } = useGetOutputPortsQuery(AssignmentFilter.All, { refetchOnMountOrArgChange: true });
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

    const cartOutputPorts = useMemo(() => {
        if (cartOutputPortIds.length === 0) {
            return [];
        }
        return outputPorts?.filter((outputPort) => cartOutputPortIds.includes(outputPort.id));
    }, [outputPorts, cartOutputPortIds]);
    const requestedOutputPorts = useMemo(
        () =>
            cartItems.map(({ outputPortId, accessModeId }) => {
                const outputPort = outputPorts.find(({ id }) => id === outputPortId);
                return { outputPortId, accessModeId: outputPort?.access_modes.length === 0 ? undefined : accessModeId };
            }),
        [cartItems, outputPorts],
    );
    const { data: outputPortDetails, isLoading: loadingDetails } = useEndpointForEach(
        outputPortsApi.endpoints.getOutputPort,
        cartOutputPorts.map(({ id, data_product_id }) => ({ id, dataProductId: data_product_id })),
    );
    const allowedConsumers = Object.fromEntries(
        cartOutputPorts.map(({ id }, i) => [id, outputPortDetails[i]?.allowed_consumers]),
    );
    const notAllowedReasons = (choice: DataProductChoiceOptions) =>
        cartOutputPorts.map((outputPort) => getNotAllowedReason(choice, outputPort, allowedConsumers[outputPort.id]));
    const tileNotAllowedText = (choice: DataProductChoiceOptions) => {
        const [first, ...others] = notAllowedReasons(choice);
        if (!first || others.some((reason) => !reason)) {
            return undefined;
        }
        return cartNotAllowedText(t, others.find((reason) => reason !== NotAllowedReason.InviteOnly) ?? first);
    };
    const dataProductsNotAllowed = tileNotAllowedText(DataProductChoiceOptions.data_product);
    const identitiesNotAllowed = tileNotAllowedText(DataProductChoiceOptions.identity);
    const onlyIdentities = !!dataProductsNotAllowed && !identitiesNotAllowed;
    const savedChoiceNotAllowed =
        savedChoice === DataProductChoiceOptions.identity ? identitiesNotAllowed : dataProductsNotAllowed;
    const fallbackChoice = onlyIdentities ? DataProductChoiceOptions.identity : null;
    const dataProductTypeChoice = savedChoice && !savedChoiceNotAllowed ? savedChoice : fallbackChoice;
    const isForIdentity = dataProductTypeChoice === DataProductChoiceOptions.identity;

    const { data: consumers, isLoading: loadingConsumers } = useEndpointForEach(
        inputPortsApi.endpoints.getInputPortsForOutputPort,
        isForIdentity
            ? cartOutputPorts.map(({ id, data_product_id }) => ({ outputPortId: id, dataProductId: data_product_id }))
            : [],
    );
    const skippedOutputPorts = isForIdentity
        ? cartOutputPorts.filter((_, i) =>
              consumers[i]?.input_ports.some(
                  ({ consuming_identity_id, status, renewal_status }) =>
                      consuming_identity_id === currentUser?.id &&
                      (status === InputPortStatus.Approved ||
                          status === InputPortStatus.Pending ||
                          renewal_status === RenewalStatus.Pending),
              ),
          )
        : [];
    const hasMissingAccessMode = cartItems.some(({ outputPortId, accessModeId }) => {
        const outputPort = outputPorts.find(({ id }) => id === outputPortId);
        return (
            outputPort !== undefined &&
            !skippedOutputPorts.includes(outputPort) &&
            outputPort.access_modes.length > 0 &&
            !outputPort.access_modes.some(({ id }) => id === accessModeId)
        );
    });
    const chosenReasons = dataProductTypeChoice
        ? notAllowedReasons(dataProductTypeChoice).map((reason, i) =>
              skippedOutputPorts.includes(cartOutputPorts[i]) ? undefined : reason,
          )
        : [];
    const notAllowedOutputPorts = cartOutputPorts.filter((_, i) => chosenReasons[i]);
    const warnings: Record<string, string> = {
        ...Object.fromEntries(
            skippedOutputPorts.map(({ id }) => [
                id,
                t('You already have access to, or an open request for, this Output Port. It will be skipped.'),
            ]),
        ),
        ...Object.fromEntries(
            cartOutputPorts.flatMap(({ id }, i) => {
                const reason = chosenReasons[i];
                return reason ? [[id, outputPortNotAllowedText(t, reason)]] : [];
            }),
        ),
    };
    const submitBlocked =
        fetchingOutputPorts || hasMissingAccessMode || loadingDetails || notAllowedOutputPorts.length > 0;

    const form = useMemo(() => {
        if (!dataProductTypeChoice || !existingOrNewChoice) {
            return null;
        }
        const submitProps = { cartOutputPorts: requestedOutputPorts, submitBlocked };
        if (dataProductTypeChoice === DataProductChoiceOptions.data_product) {
            if (existingOrNewChoice === ExistingOrNew.existing) {
                return <ExistingDataProductForm setSelectedDataProductId={setSelectedDataProductId} {...submitProps} />;
            }
            if (existingOrNewChoice === ExistingOrNew.new) {
                return <NewDataProductForm {...submitProps} />;
            }
        }
        if (dataProductTypeChoice === DataProductChoiceOptions.exploration) {
            if (existingOrNewChoice === ExistingOrNew.new) {
                return <NewExplorationForm {...submitProps} />;
            }
            if (existingOrNewChoice === ExistingOrNew.existing) {
                return <ExistingExplorationForm setSelectedExplorationId={setSelectedExplorationId} {...submitProps} />;
            }
        }
        return null;
    }, [dataProductTypeChoice, existingOrNewChoice, requestedOutputPorts, submitBlocked]);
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
    const identityOption = {
        title: t('I want access for myself'),
        description: identitiesNotAllowed ?? t('Use it directly, for example to open a dashboard or app'),
        disabled: !!identitiesNotAllowed,
        icon: <UserOutlined />,
        value: DataProductChoiceOptions.identity,
        dataCy: 'checkout-identity',
    };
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
                                description:
                                    dataProductsNotAllowed ?? t('I need a one-time answer or personal sandbox'),
                                disabled: !!dataProductsNotAllowed,
                                icon: <ExplorationOutlineIcon />,
                                value: DataProductChoiceOptions.exploration,
                                dataCy: 'checkout-explore-data',
                            },
                            {
                                title: t('I want to build Data Products'),
                                description:
                                    dataProductsNotAllowed ??
                                    t('I want to transform, govern and share data with others'),
                                disabled: !!dataProductsNotAllowed,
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
                            identityOption,
                        ]}
                    />
                    {dataProductTypeChoice && !isForIdentity && (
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
                    {dataProductTypeChoice && notAllowedOutputPorts.length > 0 && (
                        <FormIssues
                            submitFormIssues={[
                                {
                                    key: 'notAllowed',
                                    value: t(
                                        'Your choice is not possible for {{names}}. Remove it from the cart, or choose another option.',
                                        {
                                            names: notAllowedOutputPorts.map(({ name }) => name).join(', '),
                                            interpolation: { escapeValue: false },
                                        },
                                    ),
                                },
                            ]}
                        />
                    )}
                    {form}
                    {isForIdentity && (
                        <IdentityForm
                            cartOutputPorts={requestedOutputPorts}
                            skippedOutputPortNames={skippedOutputPorts.map(({ name }) => name)}
                            submitBlocked={submitBlocked || loadingConsumers}
                        />
                    )}
                </Flex>
            </Col>
            <Col span={8} style={{ position: 'sticky', top: 0, alignSelf: 'flex-start' }}>
                <CartOverview
                    loading={fetchingOutputPorts}
                    cartOutputPorts={cartOutputPorts}
                    selectedDataProductId={selectedDataProductId}
                    selectedExplorationId={selectedExplorationId}
                    dataProductTypeChoice={dataProductTypeChoice}
                    warnings={warnings}
                    allowedConsumers={allowedConsumers}
                />
            </Col>
        </Row>
    );
}

export default ExplorationsCart;
