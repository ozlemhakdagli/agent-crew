# Harbor 4.2 release plan

Harbor is a desktop program that keeps copies of project folders. Version 4.2 is the first release with scheduled copies. This plan was agreed on 12 January 2027 by the product team and is updated every Friday. Mara Lindqvist owns the plan. Changes to dates need her approval, changes to scope need the approval of the whole product team.

## Dates

The feature freeze is on 5 February 2027. After that day only fixes are merged. The first release candidate is built on 15 February and goes to the test group. The public release is on 9 March 2027. If the release candidate has a blocking fault, the public release moves by one week, and at most twice. The older version 3.9 stops getting security fixes on 30 June 2027.

## Scope

Three things are new in 4.2: scheduled copies, a restore preview and a dark theme. Scheduled copies can run hourly, daily or weekly. The restore preview shows which files would change before anything is written. Shared folders were planned for this version but have moved to 4.3, because the permission model is not ready. The mobile app is not part of this plan.

## Supported systems

Harbor 4.2 runs on Windows 11, macOS 14 or newer and Ubuntu 24.04. Windows 10 support ends with this version. The program needs 4 GB of memory and 600 MB of disk space. Copies can be kept on a local disk, on a network drive or on any storage that speaks the S3 protocol.

## Quality gates

A release candidate can go public only when all of these hold: no open blocking fault, at most 5 open major faults, and a restore test that passes on all three systems. Restoring a folder of 10 GB must take less than 8 minutes on the reference computer. Test coverage of the copy engine must stay above 85 percent. Jonas Weber signs off the gates.

## Test group

The test group has 60 volunteers from 14 companies. They receive the release candidate by e-mail and answer a short form after seven days. In version 4.1 only 38 of them sent the form back, so this time a reminder goes out on the fourth day. Reports from the group go to the tracker with the label "field".

## Risks

The biggest risk is the new scheduler: on laptops that sleep, a planned copy can be skipped. The answer is to run a missed copy within 15 minutes after the computer wakes up. The second risk is the signing certificate, which expires on 20 March 2027. Priya Nair renews it before the end of February. The third risk is translation: the German and Turkish texts arrive on 10 February, five days after the freeze.

## Rollback

If more than 2 percent of the updates fail in the first 48 hours, the update is withdrawn. Users then get version 4.1.6 again. The decision is taken by Mara Lindqvist together with the support lead. Settings made in 4.2 are kept in a separate file, so going back does not delete them.
