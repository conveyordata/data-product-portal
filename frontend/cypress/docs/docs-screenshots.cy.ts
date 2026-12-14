const customerSegmentation = '138d83af-7a12-4037-85e7-fab3383593f2';
const customerSegmentsWeekly = '811cd818-3b0d-437a-96bd-f29cbb3449d2';
const customerSegmentsWeeklyTable = '5125ae37-5c20-4ad3-9774-54d7cd480bd5';
const ownedDataProduct = 'da9e4ef1-48d5-4f3d-9094-100d3abc64b5';
const salesPerformanceModel = '86b74246-734f-4cea-a984-3dd0d27fc565';
const salesPerformance = '3d27da13-0534-4bf0-a2a1-54679ed01180';
const ceoQuestion = 'de0b6035-83b8-4fc5-8334-d8f66e742281';

const header = { x: 200, y: 0, width: 760, height: 170 };
const content = { x: 200, y: 72, width: 1080, height: 648 };

function shoot(image: string, clip?: Cypress.Dimensions) {
    cy.contains('a', /\d+\.\d+\.\d+/).should('be.visible');
    cy.get('.ant-spin-spinning, .anticon-loading').should('not.exist');
    cy.screenshot(image, { capture: 'viewport', clip });
}

function shootForm(image: string, selector: string) {
    cy.get('.ant-spin-spinning, .anticon-loading').should('not.exist');
    cy.get(selector).first().screenshot(image);
}

describe('Docs screenshots', () => {
    beforeEach(() => {
        cy.viewport(1280, 720);
    });

    it('images/homepage.png', () => {
        cy.visit('/');
        cy.contains('What would you like to do today?').should('be.visible');
        shoot('images/homepage');
    });

    it('user-guide/img/create-data-product.png', () => {
        cy.visit('/studio/new');
        cy.contains('button', 'Create').should('be.visible');
        shootForm('docs/user-facing/docs/user-guide/img/create-data-product', 'form');
    });

    it('user-guide/img/data-product-detail.png', () => {
        cy.visit(`/studio/${customerSegmentation}`);
        cy.contains('Enable targeted marketing and product strategies').should('be.visible');
        shoot('docs/user-facing/docs/user-guide/img/data-product-detail', content);
    });

    it('user-guide/img/technical-asset-modal.png', () => {
        cy.visit(`/studio/${ownedDataProduct}/technical-assets/new`);
        cy.contains('Technical Mapping').should('be.visible');
        cy.get('.ant-breadcrumb').should('contain', 'Access modes example');
        shootForm('docs/user-facing/docs/user-guide/img/technical-asset-modal', 'form');
    });

    it('user-guide/img/output-port-modal.png', () => {
        cy.visit(`/studio/${ownedDataProduct}?tab=outputs`);
        cy.contains('button', 'Add Output Port').click();
        cy.get('[data-cy="output-port-name"]').should('be.visible');
        shootForm('docs/user-facing/docs/user-guide/img/output-port-modal', '[role="dialog"]');
    });

    it('user-guide/img/linking-assets-to-output-ports.png', () => {
        cy.viewport(1600, 900);
        cy.visit(`/studio/${ownedDataProduct}?tab=outputs`);
        cy.contains('[data-cy="output-port-card"]', 'Access mode example', { timeout: 20000 }).within(() => {
            cy.contains('button', 'Link Technical Assets').click();
        });
        cy.contains('Access mode - 2 modes (unlinked output)').should('be.visible');
        shoot('docs/user-facing/docs/user-guide/img/linking-assets-to-output-ports');
    });

    it('concepts/img/data-product.png', () => {
        cy.visit(`/studio/${salesPerformanceModel}`);
        cy.contains('Evaluates sales productivity and regional performance.').should('be.visible');
        shoot('docs/user-facing/docs/concepts/img/data-product', header);
    });

    it('concepts/img/data-output.png', () => {
        cy.visit(`/studio/${customerSegmentation}/${customerSegmentsWeeklyTable}`);
        cy.contains('Customer segments weekly s3 table').should('be.visible');
        shoot('docs/user-facing/docs/concepts/img/data-output', header);
    });

    it('concepts/img/explorer-view.png', () => {
        cy.visit(`/studio/${customerSegmentation}?tab=explorer`);
        cy.get('[data-cy="graph-edge"]', { timeout: 20000 }).should('have.length.greaterThan', 0);
        cy.get('.ant-spin-spinning, .anticon-loading').should('not.exist');
        cy.wait(1000);
        cy.get('.react-flow').scrollIntoView().screenshot('docs/user-facing/docs/concepts/img/explorer-view');
    });

    it('concepts/img/exploration.png', () => {
        cy.visit(`/studio/exploration/${ceoQuestion}`);
        cy.contains('CEO Question exploration').should('be.visible');
        shoot('docs/user-facing/docs/concepts/img/exploration', header);
    });

    it('concepts/img/dataset.png', () => {
        cy.visit(`/marketplace/${customerSegmentation}/datasets/${customerSegmentsWeekly}`);
        cy.contains('Customer Segments Weekly').should('be.visible');
        shoot('docs/user-facing/docs/concepts/img/dataset', header);
    });

    it('developer-guide/img/usage.png', () => {
        cy.visit(`/studio/${salesPerformanceModel}/output-port/${salesPerformance}?tab=usage`);
        cy.contains('Queries per Consumer').should('be.visible');
        cy.get('canvas').should('have.length.at.least', 2);
        cy.wait(1500);
        shoot('docs/user-facing/docs/developer-guide/img/usage');
    });

    it('developer-guide/img/data-quality-status.png', () => {
        cy.visit(`/marketplace/${salesPerformanceModel}/datasets/${salesPerformance}`);
        cy.contains('Quality status').should('be.visible');
        shoot('docs/user-facing/docs/developer-guide/img/data-quality-status');
    });

    it('developer-guide/img/rbac.png', () => {
        cy.request('POST', '/api/v2/authz/admin', { expiry: new Date(Date.now() + 30 * 60 * 1000).toISOString() });
        cy.visit('/settings?tab=roles');
        cy.get('[data-cy="role-configuration"]').contains('Data Product').click();
        cy.contains('Solution Architect').should('be.visible');
        shoot('docs/user-facing/docs/developer-guide/img/rbac');
    });
});
