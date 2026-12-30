-- Make the products look like they have been here for a while.
UPDATE events SET created_on = created_on - INTERVAL '60 days';
UPDATE input_ports SET created_on = created_on - INTERVAL '60 days';
UPDATE input_port_requests SET
    requested_on = requested_on - INTERVAL '60 days',
    decided_on = decided_on - INTERVAL '60 days',
    created_on = created_on - INTERVAL '60 days';
DELETE FROM notifications;

-- Portal scores products once a day. Forget the run from before the products existed,
-- so it scores them when it restarts.
DELETE FROM governance_runs;
