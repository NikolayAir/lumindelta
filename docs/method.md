# Recording an SDR measurement session

## Stimulus and scale

Use full-range 8-bit neutral RGB stimuli through a documented SDR signal path. Each permitted code represents equal red, green and blue values. The recorded code describes the planned stimulus. Record the signal path, patch position, area, background and timing to describe how the stimulus reached the display. For example, the [ArgyllCMS `dispread` options](https://www.argyllcms.com/doc/dispread.html) include settings for patch position, size and background.

The CIE 1931 2° standard observer specifies the [colour-matching functions](https://cie.co.at/datatable/cie-1931-colour-matching-functions-2-degree-observer). Record the meter's geometry separately.

In the [CIE 1931 XYZ colourimetric system](https://www.cie.co.at/eilvterm/17-23-045), Y is proportional to luminance. Record absolute emission XYZ with Y in cd/m². Check the scale before using exported values. An [Argyll CTI3 export](https://www.argyllcms.com/doc/ti3_format.html) can contain XYZ normalised to white Y = 100. Look for the measured absolute white Y in the export metadata before converting such values and record the conversion and original export in the session provenance.

## Acquisition context and source records

Record the display, instrument, correction or calibration identifier, geometry and acquisition settings. Use `null` for unknown context. Preserve each repeated reading, its acquisition order and its source reference. Declare a stimulus even when no reading was obtained if it was part of the planned acquisition. That definition keeps an unmeasured patch distinguishable from a recorded zero.

Record the brightness control setting and its scale separately from measured luminance. For example, the synthetic session's `40%` describes the position of the control. It does not imply that the display produces 40% of its maximum luminance.

## What validation establishes

The loader checks the [input structure](formats.md), the declared XYZ scale and unit, the observer and the stimulus definitions. It checks that each reading refers to a declared patch and preserves the recorded XYZ values.

The loader cannot verify whether the instrument used the recorded settings or the display received the intended RGB signal. Before comparing sessions, check the original measurement records for the same physical display, instrument, signal path and patch presentation. Matching declarations alone cannot establish that the measurements are comparable.

The bundled example uses invented XYZ readings and synthetic acquisition metadata to demonstrate the loader. Conclusions about instrument accuracy, measurement uncertainty and display behaviour require evidence from acquisition.

## Interpreting a zero reading

A recorded Y of 0 cd/m² does not prove that the display emitted no light. The instrument may be unable to resolve very low luminance at the chosen settings. Check the instrument's lower measurement limit and the integration time used for the reading.
