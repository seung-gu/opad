import { PlatformPressable } from '@react-navigation/elements';
import * as Haptics from 'expo-haptics';
import { Tabs } from 'expo-router';
import { ComponentProps } from 'react';
import { Platform } from 'react-native';

type TabScreenOptions = Exclude<
  ComponentProps<typeof Tabs.Screen>['options'],
  Function | undefined
>;
type HapticTabProps = Parameters<NonNullable<TabScreenOptions['tabBarButton']>>[0];

export function HapticTab({ pressColor, hoverEffect, ...props }: HapticTabProps) {
  return (
    <PlatformPressable
      {...props}
      pressColor={typeof pressColor === 'string' ? pressColor : undefined}
      hoverEffect={
        hoverEffect
          ? {
              ...hoverEffect,
              color: typeof hoverEffect.color === 'string' ? hoverEffect.color : undefined,
            }
          : undefined
      }
      onPressIn={(ev) => {
        if (Platform.OS === 'ios') {
          Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
        }
        props.onPressIn?.(ev);
      }}
    />
  );
}